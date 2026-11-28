from django.db import models
import uuid

from core.validators import UPLOAD_VALIDATORS, safe_extension


def quote_file_path(instance, filename):
    # Random name instead of the client's original filename (predictable/unsafe).
    return f"quotes/files/{uuid.uuid4().hex}.{safe_extension(filename)}"


class Quote(models.Model):

    SERVICE_CHOICES = (
        ("latex", "LaTeX Writing"),
        ("data_analysis", "Data Analysis"),
    )

    STATUS_CHOICES = (
        ("pending", "Pending"),
        ("quoted", "Quoted"),
        ("accepted", "Accepted"),
        ("rejected", "Rejected"),
        ("expired", "Expired"),
    )
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=150)

    email = models.EmailField()

    service_category = models.CharField(max_length=20, choices=SERVICE_CHOICES)

    description = models.TextField(blank=True, null=True)

    estimated_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    expires_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Quote {self.id} - {self.service_category}"


class QuoteFile(models.Model):

    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name="files")

    file = models.FileField(upload_to=quote_file_path, validators=UPLOAD_VALIDATORS)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"File for Quote {self.quote.id}"


class DataAnalysisQuote(models.Model):

    quote = models.OneToOneField(
        Quote, on_delete=models.CASCADE, related_name="data_analysis_details"
    )

    data_type = models.CharField(max_length=20)

    analysis_objective = models.TextField(blank=True, null=True)

    charts_required = models.BooleanField(default=True)

    report_format = models.CharField(max_length=20, blank=True, null=True)

    additional_notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"DataAnalysisQuote {self.quote.id}"


class LatexQuote(models.Model):

    quote = models.OneToOneField(
        Quote, on_delete=models.CASCADE, related_name="latex_details"
    )

    conversion_type = models.CharField(max_length=30)

    estimated_pages = models.PositiveIntegerField(null=True, blank=True)

    journal_template = models.CharField(max_length=150, blank=True, null=True)

    bibliography_style = models.CharField(max_length=50, blank=True, null=True)

    figures_tables_count = models.PositiveIntegerField(null=True, blank=True)

    special_instructions = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"LatexQuote {self.quote.id}"
