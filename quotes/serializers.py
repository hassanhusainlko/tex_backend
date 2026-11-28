from rest_framework import serializers
from .models import Quote, QuoteFile, LatexQuote, DataAnalysisQuote
from django.db import transaction


class QuoteFileSerializer(serializers.ModelSerializer):

    class Meta:
        model = QuoteFile
        fields = ["id", "file", "uploaded_at"]



class DataAnalysisQuoteSerializer(serializers.ModelSerializer):

    class Meta:
        model = DataAnalysisQuote
        fields = [
            "data_type",
            "analysis_objective",
            "charts_required",
            "report_format",
            "additional_notes",
        ]

class LatexQuoteSerializer(serializers.ModelSerializer):

    class Meta:
        model = LatexQuote
        fields = [
            "conversion_type",
            "estimated_pages",
            "journal_template",
            "bibliography_style",
            "figures_tables_count",
            "special_instructions",
        ]



class CreateQuoteSerializer(serializers.Serializer):

    name = serializers.CharField()
    email = serializers.EmailField()

    service_category = serializers.ChoiceField(
        choices=["latex", "data_analysis"]
    )

    description = serializers.CharField(required=False)

    service_details = serializers.DictField()

    DETAIL_SERIALIZERS = {
        "latex": LatexQuoteSerializer,
        "data_analysis": DataAnalysisQuoteSerializer,
    }

    def validate(self, attrs):
        # Validate service_details against a whitelist of fields for the chosen
        # service, so arbitrary keys (id, quote, ...) never reach objects.create().
        detail_serializer = self.DETAIL_SERIALIZERS[attrs["service_category"]](
            data=attrs["service_details"]
        )
        if not detail_serializer.is_valid():
            raise serializers.ValidationError({"service_details": detail_serializer.errors})
        attrs["service_details"] = detail_serializer.validated_data
        return attrs

    def create(self, validated_data):

        details = validated_data.pop("service_details")

        with transaction.atomic():

            quote = Quote.objects.create(**validated_data)

            if quote.service_category == "data_analysis":
                DataAnalysisQuote.objects.create(quote=quote, **details)

            elif quote.service_category == "latex":
                LatexQuote.objects.create(quote=quote, **details)

        return quote