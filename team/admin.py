from django.contrib import admin
from .models import TeamMember


@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "role",
        "status",
        "is_available",
        "max_active_orders",
        "active_orders_count",
        "created_at",
    )

    list_filter = (
        "role",
        "status",
        "is_available",
    )

    search_fields = ("user__email", "user__first_name", "user__last_name")

    readonly_fields = ("created_at", "updated_at")

    fieldsets = (
        ("Member Info", {
            "fields": ("user", "role", "status", "is_available")
        }),
        ("Workload", {
            "fields": ("max_active_orders", "skills")
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    ordering = ("role", "status")

    @admin.display(description="Active Orders")
    def active_orders_count(self, obj):
        return obj.assigned_orders.filter(
            status__in=["assigned", "in_progress", "preview_submitted", "revision_requested"]
        ).count()

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
