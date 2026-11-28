from decimal import Decimal, InvalidOperation
import os

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import FileResponse
from django.conf import settings
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Order, LatexOrder, DataAnalysisOrder
from .permissions import IsOwnerOrAdmin, IsPlatformAdmin, is_file_locked, is_platform_admin
from .serializers import (
    OrderSerializer,
    OrderDetailSerializer,
    OrderFileSerializer,
    OrderRevisionSerializer,
    OrderStatusHistorySerializer,
    CreateOrderWithDetailsSerializer,
)
from coupons.services import validate_coupon, INVALID_COUPON_MESSAGE


class OrderViewSet(viewsets.ModelViewSet):

    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    throttle_scope = None  # per-action scopes (e.g. apply-coupon) set via @action

    def get_queryset(self):
        if is_platform_admin(self.request.user):
            return Order.objects.all().select_related("user", "assigned_to")
        return Order.objects.filter(user=self.request.user).select_related(
            "user", "assigned_to"
        )

    def create(self, request, *args, **kwargs):
        # Orders must be created through create-with-details so that the
        # service-specific details row is always created alongside the order.
        return Response(
            {"detail": "Use /orders/orders/create-with-details/ to create orders."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def update(self, request, *args, **kwargs):
        order = self.get_object()

        if not order.is_editable_by_client and not is_platform_admin(request.user):
            return Response(
                {"detail": "Editing is disabled for this order."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if not is_platform_admin(request.user):
            return Response(
                {"detail": "Only admins can delete orders."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = OrderDetailSerializer(instance, context=self.get_serializer_context())
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="download-file/(?P<file_id>[^/.]+)")
    def download_file(self, request, pk=None, file_id=None):
        order = self.get_object()

        try:
            order_file = order.files.get(id=file_id)
        except (order.files.model.DoesNotExist, ValueError):
            return Response(
                {"detail": "File not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if is_file_locked(order_file, request.user):
            return Response(
                {"detail": "The final file is available after the final payment."},
                status=status.HTTP_403_FORBIDDEN,
            )

        file_path = order_file.file.path
        if not os.path.exists(file_path):
            return Response(
                {"detail": "File not found on server."},
                status=status.HTTP_404_NOT_FOUND,
            )

        response = FileResponse(open(file_path, "rb"))
        filename = os.path.basename(file_path)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    @action(
        detail=True,
        methods=["patch"],
        url_path="set-price",
        permission_classes=[permissions.IsAuthenticated, IsPlatformAdmin],
    )
    def set_price(self, request, pk=None):
        """Admin sets the subtotal. Token (30%) and remaining (70%) are calculated from total."""
        order = self.get_object()

        if order.status != "pending_quote":
            return Response(
                {
                    "detail": "Price can only be set on orders with status 'pending_quote'."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            subtotal = Decimal(str(request.data.get("subtotal"))).quantize(Decimal("0.01"))
        except (InvalidOperation, TypeError, ValueError):
            subtotal = None
        if subtotal is None or subtotal <= 0 or subtotal >= Decimal("100000000"):
            return Response(
                {"detail": "subtotal must be a positive number."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        discount_amount = min(order.discount_amount or Decimal("0.00"), subtotal)
        total = (subtotal - discount_amount).quantize(Decimal("0.01"))
        token_amount = (total * Decimal("0.30")).quantize(Decimal("0.01"))
        remaining_amount = (total - token_amount).quantize(Decimal("0.01"))

        order.subtotal = subtotal
        order.discount_amount = discount_amount
        order.total = total
        order.token_amount = token_amount
        order.remaining_amount = remaining_amount
        order.status = "awaiting_token_payment"
        order.save(
            update_fields=[
                "subtotal",
                "discount_amount",
                "total",
                "token_amount",
                "remaining_amount",
                "status",
            ]
        )

        return Response(
            {
                "subtotal": str(subtotal),
                "discount_amount": str(discount_amount),
                "total": str(total),
                "token_amount": str(token_amount),
                "remaining_amount": str(remaining_amount),
                "status": "awaiting_token_payment",
            }
        )

    @action(detail=True, methods=["post"], url_path="apply-coupon", throttle_scope="coupon")
    def apply_coupon(self, request, pk=None):
        """User applies a coupon to the order. Calculates discount and updates total."""
        order = self.get_object()

        if order.status not in ("pending_quote", "awaiting_token_payment"):
            return Response(
                {
                    "detail": "Coupon can only be applied on pending or awaiting payment orders."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if order.applied_coupon:
            return Response(
                {"detail": "A coupon is already applied. Remove it first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        code = request.data.get("code")
        if not code:
            return Response(
                {"detail": "coupon code is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not order.subtotal:
            return Response(
                {"detail": "Admin must set the subtotal before applying a coupon."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            # Lock the order and validate+save in one transaction, so two
            # concurrent requests can't both apply a single-use coupon.
            order = Order.objects.select_for_update().get(pk=order.pk)
            if order.applied_coupon_id:
                return Response(
                    {"detail": "A coupon is already applied. Remove it first."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                result = validate_coupon(
                    code=code,
                    user=order.user,
                    order_amount=order.subtotal,
                    exclude_order_id=order.pk,
                )
            except DjangoValidationError as e:
                message = e.messages[0] if e.messages else INVALID_COUPON_MESSAGE
                return Response({"detail": message}, status=status.HTTP_400_BAD_REQUEST)

            coupon = result["coupon"]
            discount = result["discount"]
            total = result["final_price"]

            order.applied_coupon = coupon
            order.discount_amount = discount
            order.total = total
            order.token_amount = (total * Decimal("0.30")).quantize(Decimal("0.01"))
            order.remaining_amount = (total - order.token_amount).quantize(Decimal("0.01"))
            order.save(
                update_fields=[
                    "applied_coupon",
                    "discount_amount",
                    "total",
                    "token_amount",
                    "remaining_amount",
                ]
            )

        return Response(
            {
                "coupon": coupon.code,
                "subtotal": str(order.subtotal),
                "discount_amount": str(discount),
                "total": str(total),
                "token_amount": str(order.token_amount),
                "remaining_amount": str(order.remaining_amount),
            }
        )

    @action(detail=True, methods=["post"], url_path="remove-coupon")
    def remove_coupon(self, request, pk=None):
        """User removes the applied coupon. Resets discount and recalculates total."""
        order = self.get_object()

        if order.status not in ("pending_quote", "awaiting_token_payment"):
            return Response(
                {"detail": "Coupon can only be removed before payment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not order.applied_coupon:
            return Response(
                {"detail": "No coupon applied to this order."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order.applied_coupon = None
        order.discount_amount = Decimal("0.00")
        order.total = order.subtotal
        if order.subtotal:
            order.token_amount = (order.subtotal * Decimal("0.30")).quantize(
                Decimal("0.01")
            )
            order.remaining_amount = (order.subtotal - order.token_amount).quantize(
                Decimal("0.01")
            )
        order.save(
            update_fields=[
                "applied_coupon",
                "discount_amount",
                "total",
                "token_amount",
                "remaining_amount",
            ]
        )

        return Response(
            {
                "detail": "Coupon removed.",
                "subtotal": str(order.subtotal),
                "discount_amount": "0.00",
                "total": str(order.total),
                "token_amount": str(order.token_amount),
                "remaining_amount": str(order.remaining_amount),
            }
        )

    @action(detail=True, methods=["post"], url_path="upload-file")
    def upload_file(self, request, pk=None):
        ADMIN_ONLY_FILE_TYPES = {"preview", "revision", "final"}
        file_type = request.data.get("file_type")
        is_admin = is_platform_admin(request.user)

        if file_type in ADMIN_ONLY_FILE_TYPES and not is_admin:
            return Response(
                {"detail": f"Only admins can upload '{file_type}' files."},
                status=status.HTTP_403_FORBIDDEN,
            )

        order = self.get_object()
        if order.is_editable_by_client is False and not is_admin:
            return Response(
                {"detail": "Editing is disabled for this order."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = OrderFileSerializer(data=request.data, context=self.get_serializer_context())
        if serializer.is_valid():
            serializer.save(order=order, uploaded_by=request.user)
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"], url_path="request-revision")
    def request_revision(self, request, pk=None):
        order = self.get_object()
        if order.status != "preview_submitted":
            return Response(
                {"detail": "Revisions can only be requested on a submitted preview."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = OrderRevisionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(order=order, requested_by=request.user)
            order.status = "revision_requested"
            order.save(update_fields=["status"])
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"], url_path="approve-preview")
    def approve_preview(self, request, pk=None):
        order = self.get_object()
        if order.status != "preview_submitted":
            return Response(
                {"detail": "There is no submitted preview to approve."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order.status = "awaiting_final_payment"
        order.save(update_fields=["status"])
        return Response({"status": "Preview approved"})

    @action(detail=True, methods=["get"], url_path="status-history")
    def status_history(self, request, pk=None):
        order = self.get_object()
        history = order.status_history.all()
        serializer = OrderStatusHistorySerializer(history, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["post"], url_path="create-with-details")
    def create_with_details(self, request):
        serializer = CreateOrderWithDetailsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            order = Order.objects.create(
                user=request.user,
                service_category=data["service_category"],
                priority=data.get("priority", "standard"),
                status="pending_quote",
                is_editable_by_client=True,
            )

            if data["service_category"] == "latex":
                LatexOrder.objects.create(
                    order=order,
                    conversion_type=data["conversion_type"],
                    estimated_pages=data.get("estimated_pages"),
                    journal_template=data.get("journal_template"),
                    bibliography_style=data.get("bibliography_style"),
                    figures_tables_count=data.get("figures_tables_count"),
                    special_instructions=data.get("special_instructions"),
                )
            elif data["service_category"] == "data_analysis":
                DataAnalysisOrder.objects.create(
                    order=order,
                    analysis_for=data.get("analysis_for"),
                    title=data.get("title"),
                    introduction=data.get("introduction", False),
                    review_of_literature=data.get("review_of_literature", False),
                    managing_references=data.get("managing_references", False),
                    data_type=data.get("data_type"),
                    analysis_objective=data.get("analysis_objective"),
                    charts_required=data.get("charts_required", "yes"),
                    report_format=data.get("report_format"),
                    additional_notes=data.get("additional_notes"),
                )

        return Response(
            {
                "order_id": order.id,
                "service_category": order.service_category,
                "status": order.status,
                "details_created": True,
            },
            status=status.HTTP_201_CREATED,
        )
