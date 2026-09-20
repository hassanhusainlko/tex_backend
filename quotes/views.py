from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response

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
