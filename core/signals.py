from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from core.services import create_profile_for_user


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def handle_user_created(sender, instance, created, **kwargs):
    if created:
        create_profile_for_user(instance)


# NOTE: referral rewards are no longer granted on account activation (which
# made throwaway-account farming free). They are granted when the referred
# user completes their first token payment — see payments.views.cashfree_webhook.
