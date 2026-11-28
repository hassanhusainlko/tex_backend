from decimal import Decimal, InvalidOperation

from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

from orders.permissions import IsPlatformAdmin
from .models import Quote
from .serializers import CreateQuoteSerializer, QuoteFileSerializer

MAX_FILES_PER_QUOTE = 5


class QuoteViewSet(viewsets.GenericViewSet):
    """
    Public quote requests.

    Deliberately a GenericViewSet: there is no list/retrieve/update/destroy,
    so anonymous visitors cannot read or delete other people's quotes.
    Quotes are addressed by their random UUID token, never the sequential id.
    """

    queryset = Quote.objects.all().prefetch_related("files")
    permission_classes = [permissions.AllowAny]
    lookup_field = "token"
    throttle_scope = None  # per-action scopes set via @action

    @action(detail=False, methods=["post"], url_path="request-quote", throttle_scope="quotes")
    def request_quote(self, request):
        serializer = CreateQuoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quote = serializer.save()
        return Response(
            {"quote_id": quote.id, "token": str(quote.token)},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="upload-file", throttle_scope="quotes")
    def upload_file(self, request, token=None):
        quote = self.get_object()

        if quote.status != "pending":
            return Response(
                {"detail": "Files can only be added to pending quotes."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if quote.files.count() >= MAX_FILES_PER_QUOTE:
            return Response(
                {"detail": f"A quote can have at most {MAX_FILES_PER_QUOTE} files."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = QuoteFileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(quote=quote)
        return Response(serializer.data)

    @action(
        detail=True,
        methods=["patch"],
        url_path="set-price",
        permission_classes=[permissions.IsAuthenticated, IsPlatformAdmin],
    )
    def set_price(self, request, token=None):
        """Admin sets an estimated price on the quote (not the final order price)."""
        quote = self.get_object()

        try:
            price = Decimal(str(request.data.get("estimated_price"))).quantize(Decimal("0.01"))
        except (InvalidOperation, TypeError, ValueError):
            price = None
        if price is None or price <= 0:
            return Response(
                {"detail": "estimated_price must be a positive number."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        quote.estimated_price = price
        quote.status = "quoted"
        quote.save(update_fields=["estimated_price", "status"])

        return Response({
            "status": "quoted",
            "estimated_price": str(price),
            "note": "This is an estimate. Admin will set the final amount after reviewing the order files.",
        })
