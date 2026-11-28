from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.services import apply_referral_code, create_profile_for_user
from .models import Profile
from .serializers import (
    ProfileDisplaySerializer,
    ProfileUpdateSerializer,
    CreateProfileSerializer,
)



def _not_found():
    return Response({"detail": "Profile not found."}, status=status.HTTP_404_NOT_FOUND)


class ProfileAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def _get_profile(self, request):
        return Profile.objects.filter(user=request.user).select_related("referred_by").first()

    def post(self, request):
        """
        Complete the profile after signup.

        Signup auto-creates an empty profile (so the referral code exists right
        away); POST fills it in once. A profile that is already completed
        (user_type set) cannot be re-created — use PATCH/PUT to edit it.
        """
        profile = self._get_profile(request) or create_profile_for_user(request.user)

        if profile.user_type:
            return Response(
                {"detail": "Profile already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = CreateProfileSerializer(profile, data=request.data)
        serializer.is_valid(raise_exception=True)
        referral_code_input = serializer.validated_data.pop("referral_code_input", None)
        serializer.save()
        apply_referral_code(profile, referral_code_input)

        return Response(ProfileDisplaySerializer(profile).data, status=status.HTTP_201_CREATED)

    def get(self, request):
        """Get logged-in user's profile"""
        profile = self._get_profile(request)
        if profile is None:
            return _not_found()
        return Response(ProfileDisplaySerializer(profile).data)

    def patch(self, request):
        """Update profile partially"""
        return self._update(request, partial=True)

    def put(self, request):
        """Full update profile"""
        return self._update(request, partial=False)

    def _update(self, request, partial):
        profile = self._get_profile(request)
        if profile is None:
            return _not_found()
        serializer = ProfileUpdateSerializer(profile, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
