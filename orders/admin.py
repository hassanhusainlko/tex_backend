from decimal import Decimal

from django.contrib import admin
from .models import Order, OrderFile, OrderRevision, OrderStatusHistory, LatexOrder, DataAnalysisOrder


def is_team_member(user):
    return hasattr(user, "team_member") and not user.is_superuser


# ─── Inlines ──────────────────────────────────────────────────────────────────

class OrderFileInline(admin.TabularInline):
    model = OrderFile
    extra = 0
    fields = ("file", "file_type", "version", "uploaded_by", "is_active", "uploaded_at")
    readonly_fields = ("uploaded_by", "uploaded_at")

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class OrderRevisionInline(admin.TabularInline):
    model = OrderRevision
    extra = 0
    fields = ("requested_by", "message", "status", "created_at", "resolved_at")
    readonly_fields = ("requested_by", "created_at", "resolved_at")

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    fields = ("old_status", "new_status", "changed_by", "note", "changed_at")
    readonly_fields = ("old_status", "new_status", "changed_by", "changed_at")

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ─── Order Admin ──────────────────────────────────────────────────────────────

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "user_email",
        "service_category",
        "priority",
        "status",
        "payment_status",
        "subtotal",
        "discount_amount",
        "total",
        "assigned_to",
        "created_at",
    )

    list_filter = (
        "service_category",
        "status",
        "payment_status",
        "priority",
        "assigned_to",
    )

    search_fields = ("id", "user__email", "user__first_name", "user__last_name")

    readonly_fields = (
        "user",
        "discount_amount",
        "token_amount",
        "remaining_amount",
        "payment_status",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        ("Order Info", {
            "fields": (
                "user", "service_category", "priority",
                "status", "is_editable_by_client", "applied_coupon",
            )
        }),
        ("Pricing", {
            "fields": ("subtotal", "discount_amount", "total", "token_amount", "remaining_amount", "payment_status")
        }),
        ("Assignment", {
            "fields": ("assigned_to",)
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    inlines = [OrderFileInline, OrderRevisionInline, OrderStatusHistoryInline]

    ordering = ("-created_at",)

    # ── Queryset: team members only see their assigned orders ──────────────────

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if is_team_member(request.user):
            return qs.filter(assigned_to=request.user.team_member)
        return qs

    # ── Permissions ───────────────────────────────────────────────────────────

    def has_add_permission(self, request):
        return False  # orders are created via API only

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        if is_team_member(request.user):
            if obj is None:
                return True
            return obj.assigned_to == request.user.team_member
        return request.user.is_staff

    # ── Read-only fields: team members cannot touch pricing/user fields ────────

    def get_readonly_fields(self, request, obj=None):
        base = list(self.readonly_fields)
        if is_team_member(request.user):
            # team members can only change status and editable flag
            base += [
                "subtotal", "service_category", "priority", "assigned_to",
                "applied_coupon", "is_editable_by_client",
            ]
        return base

    def save_model(self, request, obj, form, change):
        if "subtotal" in form.changed_data and obj.subtotal:
            subtotal = Decimal(str(obj.subtotal)).quantize(Decimal("0.01"))
            discount = obj.discount_amount or Decimal("0.00")
            total = (subtotal - discount).quantize(Decimal("0.01"))
            obj.total = total
            obj.token_amount = (total * Decimal("0.30")).quantize(Decimal("0.01"))
            obj.remaining_amount = (total - obj.token_amount).quantize(Decimal("0.01"))
            if obj.status == "pending_quote":
                obj.status = "awaiting_token_payment"
        super().save_model(request, obj, form, change)

    # ── Display helpers ───────────────────────────────────────────────────────

    @admin.display(description="User")
    def user_email(self, obj):
        return obj.user.email


@admin.register(LatexOrder)
class LatexOrderAdmin(admin.ModelAdmin):

    list_display = ("order", "conversion_type", "estimated_pages", "bibliography_style", "figures_tables_count", "created_at")
    list_filter = ("conversion_type", "bibliography_style")
    search_fields = ("order__id", "order__user__email", "journal_template")
    readonly_fields = ("order", "created_at", "updated_at")
    ordering = ("-created_at",)

    fieldsets = (
        ("Order", {"fields": ("order",)}),
        ("LaTeX Details", {
            "fields": ("conversion_type", "estimated_pages", "journal_template", "bibliography_style", "figures_tables_count", "special_instructions"),
        }),
        ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(DataAnalysisOrder)
class DataAnalysisOrderAdmin(admin.ModelAdmin):

    list_display = ("order", "data_type", "charts_required", "report_format", "created_at")
    list_filter = ("data_type", "charts_required", "report_format")
    search_fields = ("order__id", "order__user__email", "analysis_objective")
    readonly_fields = ("order", "created_at", "updated_at")
    ordering = ("-created_at",)

    fieldsets = (
        ("Order", {"fields": ("order",)}),
        ("Analysis Details", {
            "fields": ("data_type", "analysis_objective", "charts_required", "report_format", "additional_notes"),
        }),
        ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
