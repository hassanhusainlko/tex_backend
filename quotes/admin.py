from django.contrib import admin
from .models import Quote, QuoteFile, LatexQuote, DataAnalysisQuote


class QuoteFileInline(admin.TabularInline):
    model = QuoteFile
    extra = 0
    fields = ("file", "uploaded_at")
    readonly_fields = ("uploaded_at",)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class LatexQuoteInline(admin.StackedInline):
    model = LatexQuote
    extra = 0
    fields = (
        "conversion_type", "estimated_pages", "journal_template",
        "bibliography_style", "figures_tables_count", "special_instructions",
    )
    can_delete = False


class DataAnalysisQuoteInline(admin.StackedInline):
    model = DataAnalysisQuote
    extra = 0
    fields = (
        "data_type", "analysis_objective", "charts_required",
        "report_format", "additional_notes",
    )
    can_delete = False


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "name",
        "email",
        "service_category",
        "status",
        "estimated_price",
        "created_at",
    )

    list_filter = (
        "service_category",
        "status",
    )

    search_fields = ("name", "email", "id")

    readonly_fields = ("token", "created_at", "updated_at")

    fieldsets = (
        ("Contact", {
            "fields": ("name", "email", "token")
        }),
        ("Service", {
            "fields": ("service_category", "description")
        }),
        ("Pricing & Status", {
            "fields": ("estimated_price", "status", "expires_at")
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    inlines = [QuoteFileInline, LatexQuoteInline, DataAnalysisQuoteInline]

    ordering = ("-created_at",)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
