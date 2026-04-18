from decimal import Decimal

from django.contrib import admin
from django.utils.html import format_html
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
        "colored_status",
        "payment_status",
        "final_amount",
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
        "quote",
        "token_amount",
        "remaining_amount",
        "payment_status",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        ("Order Info", {
            "fields": (
                "user", "quote", "service_category", "priority",
                "status", "is_editable_by_client", "applied_coupon",
            )
        }),
        ("Pricing", {
            "fields": ("final_amount", "token_amount", "remaining_amount", "payment_status")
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
        return False  # orders are created via quote acceptance only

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
                "final_amount", "service_category", "priority", "assigned_to",
                "applied_coupon", "is_editable_by_client",
            ]
        return base

    def save_model(self, request, obj, form, change):
        if "final_amount" in form.changed_data and obj.final_amount:
            final = Decimal(str(obj.final_amount)).quantize(Decimal("0.01"))
            obj.token_amount = (final * Decimal("0.30")).quantize(Decimal("0.01"))
            obj.remaining_amount = (final - obj.token_amount).quantize(Decimal("0.01"))
            if obj.status == "pending_quote":
                obj.status = "awaiting_token_payment"
        super().save_model(request, obj, form, change)

    # ── Display helpers ───────────────────────────────────────────────────────

    @admin.display(description="User")
    def user_email(self, obj):
        return obj.user.email

    STATUS_COLORS = {
        "awaiting_token_payment": "#f59e0b",
        "confirmed": "#3b82f6",
        "assigned": "#8b5cf6",
        "in_progress": "#6366f1",
        "preview_submitted": "#0ea5e9",
        "revision_requested": "#ef4444",
        "preview_approved": "#10b981",
        "awaiting_final_payment": "#f97316",
        "delivered": "#22c55e",
        "cancelled": "#6b7280",
    }

    @admin.display(description="Status")
    def colored_status(self, obj):
        color = self.STATUS_COLORS.get(obj.status, "#6b7280")
        label = obj.get_status_display()
        return format_html(
            '<span style="color:white;background:{};padding:2px 8px;border-radius:4px;font-size:11px">{}</span>',
            color, label,
        )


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
