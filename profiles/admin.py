from django.contrib import admin
from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "user_type",
        "country",
        "referral_code",
        "wallet_balance",
        "is_referral_rewarded",
        "created_at",
    )

    list_filter = (
        "user_type",
        "is_referral_rewarded",
        "country",
    )

    search_fields = (
        "user__email",
        "user__first_name",
        "user__last_name",
        "referral_code",
        "mobile_number",
    )

    readonly_fields = ("referral_code", "wallet_balance", "created_at", "updated_at")

    fieldsets = (
        ("User", {
            "fields": ("user", "user_type")
        }),
        ("Contact", {
            "fields": ("mobile_number", "whatsapp_number", "country")
        }),
        ("Referral & Wallet", {
            "fields": ("referral_code", "referred_by", "wallet_balance", "is_referral_rewarded")
        }),
        ("Research Info", {
            "fields": ("highest_degree", "institute"),
            "classes": ("collapse",),
        }),
        ("Corporate Info", {
            "fields": ("company", "job_title"),
            "classes": ("collapse",),
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    ordering = ("-created_at",)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
