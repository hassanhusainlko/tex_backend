from rest_framework import serializers
from django.contrib.auth import get_user_model
from core.serializers import UserSerializer
from .models import TeamMember

User = get_user_model()


class TeamMemberSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=True
    )
    user_details = UserSerializer(source="user", read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = TeamMember
        fields = ["id", "user", "user_details", "role", "role_display", "status", "is_available"]
        read_only_fields = ["id", "user_details", "role_display"]

    def validate_user(self, value):
        existing = TeamMember.objects.filter(user=value)
        if self.instance is not None:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError("User is already a team member.")
        return value


class TeamMemberListSerializer(serializers.ModelSerializer):
    user_details = UserSerializer(source="user", read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = TeamMember
        fields = ["id", "user_details", "role", "role_display", "status", "is_available"]
