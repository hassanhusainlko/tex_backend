from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from core.services import create_profile_for_user, process_referral_reward

User = settings.AUTH_USER_MODEL


@receiver(post_save, sender=User)
def handle_user_created(sender, instance, created, **kwargs):
    if created:
        extra_data = getattr(instance, "_extra_registration_data", {})
        create_profile_for_user(instance, extra_data)



@receiver(post_save, sender=User)
def handle_user_activation(sender, instance, created, **kwargs):

    if not created and instance.is_active:
        process_referral_reward(instance)