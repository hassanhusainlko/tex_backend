from decimal import Decimal

from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Order, LatexOrder, DataAnalysisOrder
from .serializers import (
    OrderSerializer,
    OrderFileSerializer,
    OrderRevisionSerializer,
    OrderStatusHistorySerializer,
    LatexOrderSerializer,
    DataAnalysisOrderSerializer,
)


class OrderViewSet(viewsets.ModelViewSet):

    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_staff:
            return Order.objects.all().select_related("user", "assigned_to")
        return Order.objects.filter(user=self.request.user).select_related("user", "assigned_to")

    def perform_create(self, serializer):
        serializer.save(
            user=self.request.user,
            status="pending_quote",
            is_editable_by_client=True,
        )

    def update(self, request, *args, **kwargs):
        order = self.get_object()

        if request.user != order.user and not request.user.is_staff:
            return Response(
                {"detail": "You cannot update this order."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not order.is_editable_by_client and not request.user.is_staff:
            return Response(
                {"detail": "Editing is disabled for this order."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if not request.user.is_staff:
            return Response(
                {"detail": "Only admins can delete orders."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["patch"], url_path="set-price")
    def set_price(self, request, pk=None):
        """Admin sets the final amount. Token (30%) and remaining (70%) are calculated automatically."""
        if not request.user.is_staff:
            return Response(
                {"detail": "Admin only."},
                status=status.HTTP_403_FORBIDDEN,
            )

        order = self.get_object()

        if order.status != "pending_quote":
            return Response(
                {
                    "detail": "Price can only be set on orders with status 'pending_quote'."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        price = request.data.get("final_amount")
        if not price:
            return Response(
                {"detail": "final_amount is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        final_amount = Decimal(str(price)).quantize(Decimal("0.01"))
        token_amount = (final_amount * Decimal("0.30")).quantize(Decimal("0.01"))
        remaining_amount = (final_amount - token_amount).quantize(Decimal("0.01"))

        order.final_amount = final_amount
        order.token_amount = token_amount
        order.remaining_amount = remaining_amount
        order.status = "awaiting_token_payment"
        order.save(
            update_fields=["final_amount", "token_amount", "remaining_amount", "status"]
        )

        return Response(
            {
                "final_amount": str(final_amount),
                "token_amount": str(token_amount),
                "remaining_amount": str(remaining_amount),
                "status": "awaiting_token_payment",
            }
        )

    @action(detail=True, methods=["post"], url_path="upload-file")
    def upload_file(self, request, pk=None):
        ADMIN_ONLY_FILE_TYPES = {"preview", "revision", "final"}
        file_type = request.data.get("file_type")

        if file_type in ADMIN_ONLY_FILE_TYPES and not request.user.is_staff:
            return Response(
                {"detail": f"Only admins can upload '{file_type}' files."},
                status=status.HTTP_403_FORBIDDEN,
            )

        order = self.get_object()
        serializer = OrderFileSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(order=order, uploaded_by=request.user)
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"], url_path="request-revision")
    def request_revision(self, request, pk=None):
        order = self.get_object()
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
        order.status = "awaiting_final_payment"
        order.save(update_fields=["status"])
        return Response({"status": "Preview approved"})

    @action(detail=True, methods=["get"], url_path="status-history")
    def status_history(self, request, pk=None):
        order = self.get_object()
        history = order.status_history.all()
        serializer = OrderStatusHistorySerializer(history, many=True)
        return Response(serializer.data)


class LatexOrderViewSet(viewsets.ModelViewSet):

    serializer_class = LatexOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_staff:
            return LatexOrder.objects.select_related("order")
        return LatexOrder.objects.filter(order__user=self.request.user).select_related("order")

    def perform_create(self, serializer):
        order = serializer.validated_data["order"]
        if order.service_category != "latex":
            raise ValueError("This order is not a LaTeX order")
        serializer.save()

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance.order.is_editable_by_client and not request.user.is_staff:
            return Response(
                {"detail": "Editing disabled for this order"},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if not request.user.is_staff:
            return Response(
                {"detail": "Only admin can delete"},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=["get"], url_path="by-order/(?P<order_id>[^/.]+)")
    def get_by_order(self, request, order_id=None):
        try:
            latex = LatexOrder.objects.get(order_id=order_id)
        except LatexOrder.DoesNotExist:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(latex).data)


class DataAnalysisOrderViewSet(viewsets.ModelViewSet):

    serializer_class = DataAnalysisOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_staff:
            return DataAnalysisOrder.objects.select_related("order")
        return DataAnalysisOrder.objects.filter(order__user=self.request.user).select_related("order")

    def perform_create(self, serializer):
        order = serializer.validated_data["order"]
        if order.service_category != "data_analysis":
            raise ValueError("This order is not a data analysis order")
        serializer.save()

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance.order.is_editable_by_client and not request.user.is_staff:
            return Response(
                {"detail": "Editing disabled for this order"},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if not request.user.is_staff:
            return Response(
                {"detail": "Only admin can delete"},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=["get"], url_path="by-order/(?P<order_id>[^/.]+)")
    def get_by_order(self, request, order_id=None):
        try:
            analysis = DataAnalysisOrder.objects.get(order_id=order_id)
        except DataAnalysisOrder.DoesNotExist:
            return Response({"detail": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(analysis).data)
