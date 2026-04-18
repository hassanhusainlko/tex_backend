from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from .serializers import (
    ProfileDisplaySerializer,
    ProfileUpdateSerializer,
    CreateProfileSerializer,
)


class ProfileAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if hasattr(request.user, "profile"):
            return Response(
                {"detail": "Profile already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = CreateProfileSerializer(
            data=request.data,
            context={"request": request},
        )

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request):
        """
        Get logged-in user's profile
        """
        try:

            profile = request.user.profile
            serializer = ProfileDisplaySerializer(profile)

            return Response(serializer.data)
        except Exception as e:
            return Response(
                {"detail": "Profile not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

    def patch(self, request):
        """
        Update profile partially
        """

        profile = request.user.profile
        serializer = ProfileUpdateSerializer(profile, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request):
        """
        Full update profile
        """

        profile = request.user.profile
        serializer = ProfileUpdateSerializer(profile, data=request.data)

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
