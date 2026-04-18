from profiles.models import Profile
from django.db import transaction
import random
import string
from django.db import transaction
from profiles.models import Profile
from coupons.services import create_referral_coupon


def generate_referral_code():
    while True:
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        if not Profile.objects.filter(referral_code=code).exists():
            return code


@transaction.atomic
def create_profile_for_user(user, extra_data):
    referral_code_input = extra_data.get("referral_code_input")

    referred_by_profile = None
    if referral_code_input:
        referred_by_profile = Profile.objects.filter(
            referral_code=referral_code_input
        ).first()

    profile = Profile.objects.create(
        user=user,
        referral_code=generate_referral_code(),
        referred_by=referred_by_profile,
        wallet_balance=0
    )

    return profile





@transaction.atomic
def process_referral_reward(user):

    profile = user.profile

    if not profile.referred_by:
        return

    if profile.is_referral_rewarded:
        return

    referrer_user = profile.referred_by.user
    referred_user = user

    create_referral_coupon(referrer_user)
    create_referral_coupon(referred_user)

    profile.is_referral_rewarded = True
    profile.save()