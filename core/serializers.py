from djoser.serializers import (
    UserSerializer as BaseUserSerializer,
    UserCreatePasswordRetypeSerializer,
)
from rest_framework import serializers

from core.services import apply_referral_code, create_profile_for_user


class CustomUserCreateSerializer(UserCreatePasswordRetypeSerializer):
    """
    Signup serializer. Registered as djoser's `user_create_password_retype`
    (the one djoser actually uses because USER_CREATE_PASSWORD_RETYPE=True),
    so the password retype check is kept and referral codes are honoured.
    """

    referral_code_input = serializers.CharField(
        required=False, allow_blank=True, write_only=True, max_length=20
    )

    class Meta(UserCreatePasswordRetypeSerializer.Meta):
        fields = tuple(UserCreatePasswordRetypeSerializer.Meta.fields) + (
            "referral_code_input",
        )

    def validate(self, attrs):
        # Keep it out of the parent's User(**attrs) password validation.
        self._referral_code_input = attrs.pop("referral_code_input", None)
        return super().validate(attrs)

    def create(self, validated_data):
        user = super().create(validated_data)
        profile = create_profile_for_user(user)  # signal already created it; idempotent
        apply_referral_code(profile, getattr(self, "_referral_code_input", None))
        return user


class UserSerializer(BaseUserSerializer):

    class Meta(BaseUserSerializer.Meta):
        fields = ["id", "username", "email", "first_name", "last_name"]
