import random
import string
from profiles.models import Profile


def generate_referral_code():
    while True:
        code = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
        if not Profile.objects.filter(referral_code=code).exists():
            return code
