import secrets
import string
from django.utils import timezone
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import Coupon, CouponUsage


def generate_coupon_code():
    alphabet = string.ascii_uppercase + string.digits
    while True:
        code = "REF-" + "".join(secrets.choice(alphabet) for _ in range(8))
        if not Coupon.objects.filter(code=code).exists():
            return code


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





INVALID_COUPON_MESSAGE = "Invalid coupon code"


def _reserved_orders(coupon, exclude_order_id=None):
    """
    Orders that have this coupon applied but have not paid yet. They count
    toward usage limits so one single-use coupon can't be applied to many
    unpaid orders at once (usage is only recorded at payment time).
    """
    from orders.models import Order  # local import: avoid circular import

    qs = Order.objects.filter(applied_coupon=coupon, payment_status="unpaid").exclude(
        status="cancelled"
    )
    if exclude_order_id is not None:
        qs = qs.exclude(pk=exclude_order_id)
    return qs


def validate_coupon(code, user, order_amount, exclude_order_id=None):
    """
    Validate a coupon for `user`. Call inside the caller's transaction.atomic()
    when the result is going to be saved, so the row lock is held until commit.
    """

    with transaction.atomic():

        coupon = (
            Coupon.objects
            .select_for_update()
            .filter(code=code)
            .first()
        )

        # Same message for "doesn't exist", "inactive" and "belongs to someone
        # else", so the endpoint can't be used to discover valid codes.
        if (
            coupon is None
            or not coupon.is_active
            or (coupon.assigned_to_id and coupon.assigned_to_id != user.id)
        ):
            raise ValidationError(INVALID_COUPON_MESSAGE)

        now = timezone.now()

        if not (coupon.valid_from <= now <= coupon.valid_to):
            raise ValidationError("Coupon expired")

        if order_amount < coupon.minimum_order_amount:
            raise ValidationError(
                f"Minimum order amount is {coupon.minimum_order_amount}"
            )

        reserved = _reserved_orders(coupon, exclude_order_id)

        # Global usage check
        if coupon.usage_limit:
            total_usage = CouponUsage.objects.filter(coupon=coupon).count() + reserved.count()
            if total_usage >= coupon.usage_limit:
                raise ValidationError("Coupon usage limit reached")

        # Per user usage
        user_usage = (
            CouponUsage.objects.filter(coupon=coupon, user=user).count()
            + reserved.filter(user=user).count()
        )
        if user_usage >= coupon.per_user_limit:
            raise ValidationError("You already used this coupon")

        # Discount calculation
        if coupon.coupon_type == "percentage":

            discount = (coupon.discount / 100) * order_amount

            if coupon.max_discount:
                discount = min(discount, coupon.max_discount)

        else:
            discount = coupon.discount

        discount = max(min(discount, order_amount), 0)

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