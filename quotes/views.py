from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction

from orders.models import Order, OrderFile, LatexOrder, DataAnalysisOrder
from .models import Quote, QuoteFile, LatexQuote, DataAnalysisQuote
from .serializers import CreateQuoteSerializer, QuoteFileSerializer


class QuoteViewSet(viewsets.ModelViewSet):

    queryset = Quote.objects.all().prefetch_related("files")
    permission_classes = [permissions.AllowAny]

    @action(detail=False, methods=["post"], url_path="request-quote")
    def request_quote(self, request):
        serializer = CreateQuoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quote = serializer.save()
        return Response({"quote_id": quote.id}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="upload-file")
    def upload_file(self, request, pk=None):
        quote = self.get_object()
        serializer = QuoteFileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(quote=quote)
        return Response(serializer.data)

    @action(detail=True, methods=["patch"], url_path="set-price")
    def set_price(self, request, pk=None):
        """Admin sets an estimated price on the quote (not the final order price)."""
        if not request.user.is_staff:
            return Response({"detail": "Admin only."}, status=status.HTTP_403_FORBIDDEN)

        quote = self.get_object()
        price = request.data.get("estimated_price")
        if not price:
            return Response({"detail": "estimated_price is required."}, status=status.HTTP_400_BAD_REQUEST)

        quote.estimated_price = price
        quote.status = "quoted"
        quote.save(update_fields=["estimated_price", "status"])

        return Response({
            "status": "quoted",
            "estimated_price": str(price),
            "note": "This is an estimate. Admin will set the final amount after reviewing the order files.",
        })

    @action(detail=True, methods=["post"], url_path="accept")
    def accept(self, request, pk=None):
        """
        Client accepts a quoted quote.
        Creates an Order in pending_quote status — no price is set yet.
        Admin will review uploaded files and set the final_amount via
        PATCH /orders/{id}/set-price/ which calculates token & remaining automatically.
        """
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)

        quote = self.get_object()

        if quote.status != "quoted":
            return Response(
                {"detail": "Quote must be in 'quoted' status before it can be accepted."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            order = Order.objects.create(
                user=request.user,
                quote=quote,
                service_category=quote.service_category,
                status="pending_quote",
                is_editable_by_client=True,
            )

            # Create service-specific detail record
            if quote.service_category == "latex":
                latex_quote = quote.latex_details
                LatexOrder.objects.create(
                    order=order,
                    conversion_type=latex_quote.conversion_type,
                    estimated_pages=latex_quote.estimated_pages,
                    journal_template=latex_quote.journal_template,
                    bibliography_style=latex_quote.bibliography_style,
                    figures_tables_count=latex_quote.figures_tables_count,
                    special_instructions=latex_quote.special_instructions,
                )

            elif quote.service_category == "data_analysis":
                analysis_quote = quote.data_analysis_details
                DataAnalysisOrder.objects.create(
                    order=order,
                    data_type=analysis_quote.data_type,
                    analysis_objective=analysis_quote.analysis_objective,
                    charts_required=analysis_quote.charts_required,
                    report_format=analysis_quote.report_format,
                    additional_notes=analysis_quote.additional_notes,
                )

            # Copy files from quote → order
            for file in quote.files.all():
                OrderFile.objects.create(
                    order=order,
                    file=file.file,
                    file_type="client_main_file",
                    version=1,
                    uploaded_by=request.user,
                )

            quote.status = "accepted"
            quote.save(update_fields=["status"])

        return Response(
            {
                "order_id": order.id,
                "status": "pending_quote",
                "note": "Order created. Admin will review and set the final amount.",
            },
            status=status.HTTP_201_CREATED,
        )
