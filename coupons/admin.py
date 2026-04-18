from django.contrib import admin
from django.utils import timezone
from .models import Coupon, CouponUsage, ReferralReward


class CouponUsageInline(admin.TabularInline):
    model = CouponUsage
    extra = 0
    fields = ("user", "order_id", "discount_applied", "created_at")
    readonly_fields = ("user", "order_id", "discount_applied", "created_at")

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):

    list_display = (
        "code",
        "coupon_type",
        "discount",
        "minimum_order_amount",
        "usage_limit",
        "times_used",
        "assigned_to",
        "valid_from",
        "valid_to",
        "is_active",
        "is_expired",
    )

    list_filter = (
        "coupon_type",
        "is_active",
    )

    search_fields = ("code", "assigned_to__email")

    readonly_fields = ("created_at",)

    fieldsets = (
        ("Coupon Details", {
            "fields": ("code", "coupon_type", "is_active", "assigned_to")
        }),
        ("Discount", {
            "fields": ("discount", "max_discount", "minimum_order_amount")
        }),
        ("Usage Limits", {
            "fields": ("usage_limit", "per_user_limit")
        }),
        ("Validity", {
            "fields": ("valid_from", "valid_to", "created_at")
        }),
    )

    inlines = [CouponUsageInline]

    ordering = ("-created_at",)

    @admin.display(description="Times Used")
    def times_used(self, obj):
        return obj.usages.count()

    @admin.display(description="Expired", boolean=True)
    def is_expired(self, obj):
        return timezone.now() > obj.valid_to


@admin.register(CouponUsage)
class CouponUsageAdmin(admin.ModelAdmin):

    list_display = ("coupon", "user", "order_id", "discount_applied", "created_at")

    list_filter = ("coupon__coupon_type",)

    search_fields = ("coupon__code", "user__email", "order_id")

    readonly_fields = ("coupon", "user", "order_id", "discount_applied", "created_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(ReferralReward)
class ReferralRewardAdmin(admin.ModelAdmin):

    list_display = ("referrer", "referred_user", "coupon", "created_at")

    search_fields = ("referrer__referral_code", "referred_user__referral_code")

    readonly_fields = ("referrer", "referred_user", "coupon", "created_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
