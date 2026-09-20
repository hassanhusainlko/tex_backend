from rest_framework import serializers
from .models import (
    Order,
    OrderFile,
    OrderRevision,
    OrderStatusHistory,
    LatexOrder,
    DataAnalysisOrder,
)


class OrderSerializer(serializers.ModelSerializer):

    class Meta:
        model = Order
        fields = [
            "id",
            "user",
            "service_category",
            "priority",
            "status",
            "payment_status",
            "subtotal",
            "discount_amount",
            "total",
            "token_amount",
            "remaining_amount",
            "assigned_to",
            "applied_coupon",
            "is_editable_by_client",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "user",
            "status",
            "payment_status",
            "subtotal",
            "discount_amount",
            "total",
            "token_amount",
            "remaining_amount",
            "created_at",
            "updated_at",
        ]


class OrderFileSerializer(serializers.ModelSerializer):

    class Meta:
        model = OrderFile
        fields = [
            "id",
            "order",
            "file",
            "file_type",
            "version",
            "uploaded_by",
            "uploaded_at",
        ]
        read_only_fields = ["id", "order", "version", "uploaded_by", "uploaded_at"]


class OrderDetailSerializer(serializers.ModelSerializer):

    files = OrderFileSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "user",
            "service_category",
            "priority",
            "status",
            "payment_status",
            "subtotal",
            "discount_amount",
            "total",
            "token_amount",
            "remaining_amount",
            "assigned_to",
            "applied_coupon",
            "is_editable_by_client",
            "files",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "user",
            "status",
            "payment_status",
            "subtotal",
            "discount_amount",
            "total",
            "token_amount",
            "remaining_amount",
            "created_at",
            "updated_at",
        ]


class OrderRevisionSerializer(serializers.ModelSerializer):

    class Meta:
        model = OrderRevision
        fields = [
            "id",
            "requested_by",
            "message",
            "status",
            "created_at",
            "resolved_at",
        ]
        read_only_fields = ["requested_by", "status", "created_at", "resolved_at"]


class OrderStatusHistorySerializer(serializers.ModelSerializer):

    class Meta:
        model = OrderStatusHistory
        fields = [
            "id",
            "order",
            "old_status",
            "new_status",
            "changed_by",
            "changed_at",
            "note",
        ]
        read_only_fields = ["changed_at"]


class CreateOrderWithDetailsSerializer(serializers.Serializer):

    SERVICE_CHOICES = (("latex", "LaTeX"), ("data_analysis", "Data Analysis"))
    PRIORITY_CHOICES = (("standard", "Standard"), ("urgent", "Urgent"))

    service_category = serializers.ChoiceField(choices=SERVICE_CHOICES)
    priority = serializers.ChoiceField(choices=PRIORITY_CHOICES, default="standard")

    # LaTeX fields
    conversion_type = serializers.ChoiceField(
        choices=LatexOrder.CONVERSION_CHOICES, required=False
    )
    estimated_pages = serializers.IntegerField(required=False, allow_null=True)
    journal_template = serializers.CharField(
        required=False, allow_blank=True, allow_null=True
    )
    bibliography_style = serializers.ChoiceField(
        choices=LatexOrder.BIBLIOGRAPHY_CHOICES, required=False, allow_null=True
    )
    figures_tables_count = serializers.IntegerField(required=False, allow_null=True)
    special_instructions = serializers.CharField(
        required=False, allow_blank=True, allow_null=True
    )

    # Data Analysis fields
    analysis_for = serializers.ChoiceField(
        choices=DataAnalysisOrder.ANALYSIS_FOR_CHOICES, required=False, allow_null=True
    )
    title = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    introduction = serializers.BooleanField(required=False, default=False)
    review_of_literature = serializers.BooleanField(required=False, default=False)
    managing_references = serializers.BooleanField(required=False, default=False)
    data_type = serializers.ChoiceField(
        choices=DataAnalysisOrder.DATA_TYPE_CHOICES, required=False, allow_null=True
    )
    analysis_objective = serializers.CharField(
        required=False, allow_blank=True, allow_null=True
    )
    charts_required = serializers.ChoiceField(
        choices=DataAnalysisOrder.CHART_CHOICES, required=False, default="yes"
    )
    report_format = serializers.ChoiceField(
        choices=DataAnalysisOrder.REPORT_FORMAT_CHOICES, required=False, allow_null=True
    )
    additional_notes = serializers.CharField(
        required=False, allow_blank=True, allow_null=True
    )

    def validate(self, data):
        service = data.get("service_category")

        if service == "latex":
            if not data.get("conversion_type"):
                raise serializers.ValidationError(
                    {"conversion_type": "conversion_type is required for latex orders."}
                )

        elif service == "data_analysis":
            if not data.get("data_type"):
                raise serializers.ValidationError(
                    {"data_type": "data_type is required for data_analysis orders."}
                )

        return data
