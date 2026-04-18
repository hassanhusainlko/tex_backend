from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "order",
        "payment_type",
        "amount",
        "status",
        "gateway_order_id",
        "created_at",
        "paid_at",
    )

    list_filter = (
        "payment_type",
        "status",
    )

    search_fields = (
        "order__id",
        "gateway_order_id",
        "gateway_payment_id",
        "order__user__email",
    )

    readonly_fields = (
        "order",
        "payment_type",
        "amount",
        "gateway_order_id",
        "gateway_payment_id",
        "gateway_signature",
        "created_at",
        "paid_at",
    )

    fieldsets = (
        ("Payment Info", {
            "fields": ("order", "payment_type", "amount", "status")
        }),
        ("Gateway", {
            "fields": ("gateway_order_id", "gateway_payment_id", "gateway_signature"),
            "classes": ("collapse",),
        }),
        ("Timestamps", {
            "fields": ("created_at", "paid_at"),
        }),
    )

    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
