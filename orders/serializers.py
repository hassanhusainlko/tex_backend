from rest_framework import serializers
from .models import Order, OrderFile, OrderRevision, OrderStatusHistory, LatexOrder, DataAnalysisOrder


class OrderSerializer(serializers.ModelSerializer):

    class Meta:
        model = Order
        fields = [
            "id",
            "user",
            "quote",
            "service_category",
            "priority",
            "status",
            "payment_status",
            "final_amount",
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
            "final_amount",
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
        read_only_fields = ["order", "version", "uploaded_by", "uploaded_at"]


class OrderRevisionSerializer(serializers.ModelSerializer):

    class Meta:
        model = OrderRevision
        fields = [
            "id",
            "order",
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


class LatexOrderSerializer(serializers.ModelSerializer):

    class Meta:
        model = LatexOrder
        fields = [
            "id",
            "order",
            "conversion_type",
            "estimated_pages",
            "journal_template",
            "bibliography_style",
            "figures_tables_count",
            "special_instructions",
        ]


class DataAnalysisOrderSerializer(serializers.ModelSerializer):

    class Meta:
        model = DataAnalysisOrder
        fields = [
            "id",
            "order",
            "data_type",
            "analysis_objective",
            "charts_required",
            "report_format",
            "additional_notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]
