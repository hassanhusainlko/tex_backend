from rest_framework import serializers
from .models import Profile
from core.services import generate_referral_code


class ProfileDisplaySerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    referred_by_code = serializers.CharField(
        source="referred_by.referral_code",
        read_only=True
    )

    class Meta:
        model = Profile
        fields = [
            "user_email",
            "user_type",
            "mobile_number",
            "whatsapp_number",
            "country",
            "referral_code",
            "referred_by_code",
            "wallet_balance",
            "highest_degree",
            "institute",
            "company",
            "job_title",
            "created_at",
        ]
        read_only_fields = [
            "referral_code",
            "wallet_balance",
            "created_at",
            "user_email",
            "referred_by_code",
        ]


class ProfileUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Profile
        fields = [
            "user_type",
            "mobile_number",
            "whatsapp_number",
            "country",
            "highest_degree",
            "institute",
            "company",
            "job_title",
        ]


class CreateProfileSerializer(serializers.ModelSerializer):

    referral_code_input = serializers.CharField(required=False, write_only=True)

    class Meta:
        model = Profile
        fields = [
            "user_type",
            "mobile_number",
            "whatsapp_number",
            "country",
            "highest_degree",
            "institute",
            "company",
            "job_title",
            "referral_code_input",
        ]

    def create(self, validated_data):
        referral_code_input = validated_data.pop("referral_code_input", None)
        user = self.context["request"].user

        referred_by = None
        if referral_code_input:
            referred_by = Profile.objects.filter(referral_code=referral_code_input).first()

        return Profile.objects.create(
            user=user,
            referral_code=generate_referral_code(),
            referred_by=referred_by,
            **validated_data,
        )