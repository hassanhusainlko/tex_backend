from django.db import models
from django.conf import settings

User = settings.AUTH_USER_MODEL


class Profile(models.Model):
    USER_TYPE_CHOICES = (
        ("research", "Research Scholar"),
        ("corporate", "Corporate Professional"),
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )

    user_type = models.CharField(max_length=20, choices=USER_TYPE_CHOICES)

    mobile_number = models.CharField(max_length=15)
    whatsapp_number = models.CharField(max_length=15)
    country = models.CharField(max_length=100)

    referral_code = models.CharField(max_length=20, unique=True, null=True, blank=True)
    referred_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="referrals",
    )

    wallet_balance = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_referral_rewarded = models.BooleanField(default=False)

    # Research fields
    highest_degree = models.CharField(max_length=100, blank=True, null=True)
    institute = models.CharField(max_length=150, blank=True, null=True)

    # Corporate fields
    company = models.CharField(max_length=150, blank=True, null=True)
    job_title = models.CharField(max_length=100, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["referral_code"]),
        ]
