from django.urls import reverse
from rest_framework import serializers

from core.validators import UPLOAD_VALIDATORS
from .permissions import is_file_locked
from .models import (
    Order,
    OrderFile,
    OrderRevision,
    OrderStatusHistory,
    LatexOrder,
    DataAnalysisOrder,
)


PROTECTED_ORDER_FIELDS = [
    "user",
    "status",
    "payment_status",
    "subtotal",
    "discount_amount",
    "total",
    "token_amount",
    "remaining_amount",
    # Must never be client-writable: assignment, coupon (use apply-coupon),
    # and the edit lock (only admins toggle it via the admin panel).
    "assigned_to",
    "applied_coupon",
    "is_editable_by_client",
    "created_at",
    "updated_at",
]

# Fields that affect pricing; locked once the order has left pending_quote.
PRICE_AFFECTING_FIELDS = ("service_category", "priority")


class OrderSerializer(serializers.ModelSerializer):

    def validate(self, attrs):
        instance = self.instance
        if instance is not None and instance.status != "pending_quote":
            changed = [
                f for f in PRICE_AFFECTING_FIELDS
                if f in attrs and attrs[f] != getattr(instance, f)
            ]
            if changed:
                raise serializers.ValidationError(
                    {f: "Cannot be changed after the order has been quoted." for f in changed}
                )
        return attrs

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
        read_only_fields = PROTECTED_ORDER_FIELDS


class OrderFileSerializer(serializers.ModelSerializer):

    # Never expose the raw /media/ URL: that would bypass the download checks
    # (ownership and the final-file payment lock). Clients get a link to the
    # protected download endpoint instead.
    # Redeclaring the field drops the model's validators, so re-attach them.
    file = serializers.FileField(write_only=True, validators=UPLOAD_VALIDATORS)
    download_url = serializers.SerializerMethodField()
    is_locked = serializers.SerializerMethodField()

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
            "download_url",
            "is_locked",
        ]
        read_only_fields = ["id", "order", "version", "uploaded_by", "uploaded_at"]

    def _user(self):
        request = self.context.get("request")
        return getattr(request, "user", None)

    def get_is_locked(self, obj):
        return is_file_locked(obj, self._user())

    def get_download_url(self, obj):
        if self.get_is_locked(obj):
            return None
        path = reverse("orders-download-file", kwargs={"pk": obj.order_id, "file_id": obj.id})
        request = self.context.get("request")
        return request.build_absolute_uri(path) if request else path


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
        read_only_fields = PROTECTED_ORDER_FIELDS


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
