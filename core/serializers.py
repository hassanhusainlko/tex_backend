from djoser.serializers import (
    UserSerializer as BaseUserSerializer,
    UserCreateSerializer as BaseUserCreateSerializer,
)
from django.conf import settings
from rest_framework import serializers

User = settings.AUTH_USER_MODEL


from djoser.serializers import UserCreateSerializer
from rest_framework import serializers
from django.contrib.auth import get_user_model
from core.services import create_profile_for_user
from profiles.models import Profile


class CustomUserCreateSerializer(UserCreateSerializer):

    referral_code_input = serializers.CharField(required=False)

    class Meta(UserCreateSerializer.Meta):
        fields = ("id", "email", "password", "referral_code_input")

    def create(self, validated_data):
        referral_code_input = validated_data.pop("referral_code_input", None)

        user = super().create(validated_data)

        # Attach temporary registration data
        user._extra_registration_data = {"referral_code_input": referral_code_input}

        return user


class UserSerializer(BaseUserSerializer):

    class Meta(BaseUserSerializer.Meta):
        fields = ["id", "username", "email", "first_name", "last_name"]
