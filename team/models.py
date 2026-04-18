from django.db import models
from django.conf import settings


from django.db import models
from django.conf import settings


class TeamMember(models.Model):

    ROLE_CHOICES = (
        ("latex_writer", "LaTeX Writer"),
        ("data_analyst", "Data Analyst"),
    )

    STATUS_CHOICES = (
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("suspended", "Suspended"),
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="team_member"
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="active"
    )

    # Workload management
    max_active_orders = models.PositiveIntegerField(default=5)

    # Skill tagging
    skills = models.JSONField(
        blank=True,
        null=True,
        help_text="List of skills like ['Python', 'R', 'SPSS']"
    )

    # Availability
    is_available = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "team"
        indexes = [
            models.Index(fields=["role", "status"]),
            models.Index(fields=["is_available"]),
        ]

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.get_role_display()}"