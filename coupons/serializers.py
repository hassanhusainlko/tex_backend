from rest_framework import serializers
from .models import Coupon


class CouponSerializer(serializers.ModelSerializer):

    class Meta:
        model = Coupon
        fields = [
            "id",
            "code",
            "coupon_type",
            "discount",
            "max_discount",
            "minimum_order_amount",
            "valid_from",
            "valid_to",
            "assigned_to",
            "is_active",
        ]
        read_only_fields = ["id"]


class CouponValidationSerializer(serializers.Serializer):

    code = serializers.CharField()
    order_amount = serializers.DecimalField(max_digits=10, decimal_places=2)