from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from uuid import uuid4

from core.validators import UPLOAD_VALIDATORS, safe_extension


def order_file_path(instance, filename):
    # Full random name: not guessable, and the client never controls the path.
    return f"orders/{instance.order.id}/{uuid4().hex}.{safe_extension(filename)}"


# This model represents a client's order for a service, such as LaTeX writing or data analysis. It includes fields for tracking the user who placed the order, the service category, priority level, current status, payment status, quoted price, and assigned team member. The is_editable_by_client field indicates whether the client can make changes to the order after it has been placed.
class Order(models.Model):

    SERVICE_CHOICES = (
        ("latex", "LaTeX Writing"),
        ("data_analysis", "Data Analysis"),
    )

    PRIORITY_CHOICES = (
        ("standard", "Standard"),
        ("urgent", "Urgent"),
    )

    STATUS_CHOICES = (
        ("pending_quote", "Pending Quote"),
        ("awaiting_token_payment", "Awaiting Token Payment"),
        ("confirmed", "Confirmed"),
        ("assigned", "Assigned"),
        ("in_progress", "In Progress"),
        ("preview_submitted", "Preview Submitted"),
        ("revision_requested", "Revision Requested"),
        ("preview_approved", "Preview Approved"),
        ("awaiting_final_payment", "Awaiting Final Payment"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    )

    PAYMENT_STATUS_CHOICES = (
        ("unpaid", "Unpaid"),
        ("partially_paid", "Partially Paid"),
        ("paid", "Paid"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orders"
    )

    service_category = models.CharField(max_length=20, choices=SERVICE_CHOICES)

    priority = models.CharField(
        max_length=20, choices=PRIORITY_CHOICES, default="standard"
    )

    status = models.CharField(
        max_length=30, choices=STATUS_CHOICES, default="pending_quote"
    )

    payment_status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default="unpaid"
    )

    subtotal = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    discount_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0
    )
    total = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    token_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    remaining_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )

    assigned_to = models.ForeignKey(
        "team.TeamMember",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_orders",
    )

    is_editable_by_client = models.BooleanField(default=True)

    applied_coupon = models.ForeignKey(
        "coupons.Coupon", on_delete=models.SET_NULL, null=True, blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["assigned_to", "status"]),
        ]

    def __str__(self):
        return f"Order #{self.id}"

    def save(self, *args, **kwargs):

        old_status = None

        if self.pk:
            old_status = (
                Order.objects.filter(pk=self.pk)
                .values_list("status", flat=True)
                .first()
            )

        super().save(*args, **kwargs)

        if old_status != self.status:

            OrderStatusHistory.objects.create(
                order=self, old_status=old_status, new_status=self.status
            )


# This model allows clients to upload files related to their orders, such as the main manuscript, supporting documents, figures, or templates. The file_type field categorizes the files, while the version field helps track different iterations of the same file. The uploaded_by field records who uploaded the file, and the is_active field can be used to manage which files are currently relevant to the order.
class OrderFile(models.Model):

    FILE_TYPE_CHOICES = (
        ("client_main_file", "Main File"),
        ("client_supporting_file", "Supporting File"),
        ("client_figure", "Figure/Image"),
        ("client_template", "Journal Template"),
        ("preview", "Preview File"),
        ("revision", "Revision File"),
        ("final", "Final File"),
    )

    order = models.ForeignKey(
        "orders.Order", on_delete=models.CASCADE, related_name="files"
    )

    file = models.FileField(upload_to=order_file_path, validators=UPLOAD_VALIDATORS)

    file_type = models.CharField(max_length=50, choices=FILE_TYPE_CHOICES)

    version = models.PositiveIntegerField(default=1)

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )

    is_active = models.BooleanField(default=True)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
        indexes = [
            models.Index(fields=["order", "file_type"]),
        ]

    def __str__(self):
        return f"{self.file_type} v{self.version} for Order {self.order.id}"


# This model allows clients to request revisions on their orders, providing a message that explains what changes they want. The status field tracks whether the revision is still pending or has been resolved by the team. The created_at and resolved_at fields provide timestamps for when the revision was requested and when it was addressed, which can help with tracking and accountability.
class OrderRevision(models.Model):

    STATUS_CHOICES = (
        ("pending", "Pending"),
        ("resolved", "Resolved"),
    )

    order = models.ForeignKey(
        "orders.Order", on_delete=models.CASCADE, related_name="revisions"
    )

    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    message = models.TextField()

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Revision for Order {self.order.id}"


# This model tracks the history of status changes for each order, including who made the change and when. It can be used for auditing and providing transparency to clients about the progress of their orders.
class OrderStatusHistory(models.Model):

    order = models.ForeignKey(
        "orders.Order", on_delete=models.CASCADE, related_name="status_history"
    )

    old_status = models.CharField(max_length=30, null=True, blank=True)

    new_status = models.CharField(max_length=30)

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )

    changed_at = models.DateTimeField(auto_now_add=True)

    note = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ["-changed_at"]

    def __str__(self):
        return f"Order {self.order.id}: {self.old_status} → {self.new_status}"


class LatexOrder(models.Model):

    CONVERSION_CHOICES = (
        ("pdf_to_latex", "PDF to LaTeX"),
        ("word_to_latex", "Word to LaTeX"),
        ("editable_pdf_to_latex", "Editable PDF to LaTeX"),
        ("latex_editing", "LaTeX Editing"),
    )

    BIBLIOGRAPHY_CHOICES = (
        ("apa", "APA"),
        ("ieee", "IEEE"),
        ("harvard", "Harvard"),
        ("chicago", "Chicago"),
        ("bibtex", "BibTeX"),
        ("other", "Other"),
    )

    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.CASCADE,
        related_name="latex_details",
    )
    conversion_type = models.CharField(max_length=30, choices=CONVERSION_CHOICES)
    estimated_pages = models.PositiveIntegerField(null=True, blank=True)
    journal_template = models.CharField(max_length=150, null=True, blank=True)
    bibliography_style = models.CharField(
        max_length=20, choices=BIBLIOGRAPHY_CHOICES, null=True, blank=True
    )
    figures_tables_count = models.PositiveIntegerField(null=True, blank=True)
    special_instructions = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"LaTeX details for Order {self.order.id}"


class DataAnalysisOrder(models.Model):

    DATA_TYPE_CHOICES = (
        ("excel", "Excel"),
        ("csv", "CSV"),
        ("sql", "SQL"),
        ("spss", "SPSS"),
        ("stata", "Stata"),
        ("other", "Other"),
    )

    CHART_CHOICES = (
        ("yes", "Yes"),
        ("no", "No"),
    )

    REPORT_FORMAT_CHOICES = (
        ("pdf", "PDF Report"),
        ("docx", "Word Report"),
        ("latex", "LaTeX Report"),
        ("other", "Other"),
    )

    ANALYSIS_FOR_CHOICES = (
        ("research_article", "Research Article"),
        ("pg_dissertation", "PG Dissertation"),
        ("phd_thesis", "PhD Thesis"),
    )

    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.CASCADE,
        related_name="data_analysis_details",
    )
    analysis_for = models.CharField(
        max_length=20, choices=ANALYSIS_FOR_CHOICES, null=True, blank=True
    )
    title = models.TextField(blank=True, null=True)
    introduction = models.BooleanField(default=False)
    review_of_literature = models.BooleanField(default=False)
    managing_references = models.BooleanField(default=False)
    data_type = models.CharField(
        max_length=20, choices=DATA_TYPE_CHOICES, null=True, blank=True
    )
    analysis_objective = models.TextField(blank=True, null=True)
    charts_required = models.CharField(
        max_length=10, choices=CHART_CHOICES, default="yes"
    )
    report_format = models.CharField(
        max_length=20, choices=REPORT_FORMAT_CHOICES, null=True, blank=True
    )
    additional_notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["data_type"]),
        ]

    def __str__(self):
        return f"Data Analysis details for Order {self.order.id}"
