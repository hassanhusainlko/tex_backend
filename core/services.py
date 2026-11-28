import secrets
import string

from django.db import transaction

from coupons.services import create_referral_coupon
from profiles.models import Profile

REFERRAL_ALPHABET = string.ascii_uppercase + string.digits


def generate_referral_code():
    while True:
        code = "".join(secrets.choice(REFERRAL_ALPHABET) for _ in range(8))
        if not Profile.objects.filter(referral_code=code).exists():
            return code


def create_profile_for_user(user):
    profile, _ = Profile.objects.get_or_create(
        user=user,
        defaults={"referral_code": generate_referral_code(), "wallet_balance": 0},
    )
    return profile


def apply_referral_code(profile, referral_code_input):
    """Link profile to its referrer. No-op if already referred, unknown code or self-referral."""
    if not referral_code_input or profile.referred_by_id:
        return False
    referrer = (
        Profile.objects.filter(referral_code=referral_code_input.strip().upper())
        .exclude(pk=profile.pk)
        .first()
    )
    if referrer is None:
        return False
    profile.referred_by = referrer
    profile.save(update_fields=["referred_by"])
    return True


@transaction.atomic
def process_referral_reward(user):
    """Grant both users a referral coupon once. Called after the first paid order."""
    profile = (
        Profile.objects.select_for_update()
        .select_related("referred_by__user")
        .filter(user=user)
        .first()
    )
    if profile is None or not profile.referred_by or profile.is_referral_rewarded:
        return

    referrer_user = profile.referred_by.user
    if referrer_user.pk == user.pk:
        return

    create_referral_coupon(referrer_user)
    create_referral_coupon(user)

    profile.is_referral_rewarded = True
    profile.save(update_fields=["is_referral_rewarded"])
