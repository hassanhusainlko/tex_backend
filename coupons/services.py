import random
import string
from django.utils import timezone
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import Coupon, CouponUsage


def generate_coupon_code():
    return "REF-" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))


def create_referral_coupon(user):

    now = timezone.now()

    coupon = Coupon.objects.create(
        code=generate_coupon_code(),
        coupon_type="referral",
        discount=500,
        minimum_order_amount=2000,
        usage_limit=1,
        per_user_limit=1,
        assigned_to=user,
        valid_from=now,
        valid_to=now + timedelta(days=30),
        is_active=True
    )

    return coupon





def validate_coupon(code, user, order_amount):

    with transaction.atomic():

        try:
            coupon = (
                Coupon.objects
                .select_for_update()
                .get(code=code)
            )
        except Coupon.DoesNotExist:
            raise ValidationError("Invalid coupon code")

        now = timezone.now()

        if not coupon.is_active:
            raise ValidationError("Coupon inactive")

        if not (coupon.valid_from <= now <= coupon.valid_to):
            raise ValidationError("Coupon expired")

        if coupon.assigned_to and coupon.assigned_to != user:
            raise ValidationError("Coupon not assigned to this user")

        if order_amount < coupon.minimum_order_amount:
            raise ValidationError(
                f"Minimum order amount is {coupon.minimum_order_amount}"
            )

        # Global usage check
        if coupon.usage_limit:

            total_usage = CouponUsage.objects.filter(
                coupon=coupon
            ).count()

            if total_usage >= coupon.usage_limit:
                raise ValidationError("Coupon usage limit reached")

        # Per user usage
        user_usage = CouponUsage.objects.filter(
            coupon=coupon,
            user=user
        ).count()

        if user_usage >= coupon.per_user_limit:
            raise ValidationError("You already used this coupon")

        # Discount calculation
        if coupon.coupon_type == "percentage":

            discount = (coupon.discount / 100) * order_amount

            if coupon.max_discount:
                discount = min(discount, coupon.max_discount)

        else:
            discount = coupon.discount

        discount = min(discount, order_amount)

        return {
            "coupon": coupon,
            "discount": discount,
            "final_price": order_amount - discount
        }


def record_coupon_usage(coupon, user, order_id, discount):

    with transaction.atomic():

        CouponUsage.objects.create(
            coupon=coupon,
            user=user,
            order_id=order_id,
            discount_applied=discount
        )