import time

from django.db import models
from django.utils import timezone
from uuid import uuid4
from django.conf import settings
from profiles.models import Profile


class Coupon(models.Model):

    COUPON_TYPE = (
        ("percentage", "Percentage"),
        ("fixed", "Fixed Amount"),
        ("referral", "Referral Reward"),
        ("promotional", "Promotional"),
    )

    code = models.CharField(max_length=50, unique=True)

    coupon_type = models.CharField(
        max_length=20, choices=COUPON_TYPE, default="promotional"
    )

    discount = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    max_discount = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )

    minimum_order_amount = models.DecimalField(
        max_digits=8, decimal_places=2, default=0
    )

    usage_limit = models.IntegerField(
        null=True, blank=True, help_text="Total number of times coupon can be used"
    )

    per_user_limit = models.IntegerField(default=1)

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="coupons",
    )

    valid_from = models.DateTimeField(default=timezone.now)

    valid_to = models.DateTimeField()

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField( default=timezone.now)

    class Meta:
        app_label = "coupons"
        indexes = [
            models.Index(fields=["code"]),
            models.Index(fields=["valid_from", "valid_to"]),
        ]

    @property
    def active(self):
        now = timezone.now()
        return self.is_active and self.valid_from <= now <= self.valid_to

    def __str__(self):
        return self.code


class ReferralReward(models.Model):

    referrer = models.ForeignKey(
        Profile, on_delete=models.CASCADE, related_name="earned_rewards"
    )

    referred_user = models.OneToOneField(
        Profile, on_delete=models.CASCADE, related_name="referral_reward"
    )

    coupon = models.ForeignKey(
        Coupon, on_delete=models.CASCADE, related_name="referral_rewards"
    )

    created_at = models.DateTimeField(default=timezone.now)


class CouponUsage(models.Model):

    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name="usages")

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    order_id = models.CharField(max_length=50)

    discount_applied = models.DecimalField(max_digits=8, decimal_places=2)

    created_at = models.DateTimeField(default=timezone.now)
