from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from django.contrib.auth import get_user_model
from orders.permissions import IsPlatformAdmin
from .models import TeamMember
from .serializers import TeamMemberSerializer, TeamMemberListSerializer

User = get_user_model()


class TeamMemberListCreateView(APIView):
    """
    GET: List all team members
    POST: Create a new team member
    """

    permission_classes = [permissions.IsAuthenticated, IsPlatformAdmin]

    def get(self, request):
        role = request.query_params.get("role")
        member_status = request.query_params.get("status")

        team_members = TeamMember.objects.select_related("user").all()

        if role:
            team_members = team_members.filter(role=role)
        if member_status:
            team_members = team_members.filter(status=member_status)

        serializer = TeamMemberListSerializer(team_members, many=True)
        return Response(
            {"success": True, "data": serializer.data, "count": len(serializer.data)},
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = TeamMemberSerializer(data=request.data)
        if serializer.is_valid():
            team_member = serializer.save()
            return Response(
                {
                    "success": True,
                    "message": "Team member created successfully",
                    "data": TeamMemberSerializer(team_member).data,
                },
                status=status.HTTP_201_CREATED,
            )
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )


class TeamMemberDetailView(APIView):
    """
    GET: Retrieve a team member
    PUT: Update a team member
    PATCH: Partially update a team member
    DELETE: Delete a team member
    """

    permission_classes = [permissions.IsAuthenticated, IsPlatformAdmin]

    def get_object(self, pk):
        try:
            return TeamMember.objects.select_related("user").get(pk=pk)
        except TeamMember.DoesNotExist:
            return None

    def get(self, request, pk):
        team_member = self.get_object(pk)
        if not team_member:
            return Response(
                {"success": False, "message": "Team member not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = TeamMemberSerializer(team_member)
        return Response(
            {"success": True, "data": serializer.data}, status=status.HTTP_200_OK
        )

    def put(self, request, pk):
        team_member = self.get_object(pk)
        if not team_member:
            return Response(
                {"success": False, "message": "Team member not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = TeamMemberSerializer(team_member, data=request.data)
        if serializer.is_valid():
            team_member = serializer.save()
            return Response(
                {
                    "success": True,
                    "message": "Team member updated successfully",
                    "data": TeamMemberSerializer(team_member).data,
                },
                status=status.HTTP_200_OK,
            )
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    def patch(self, request, pk):
        team_member = self.get_object(pk)
        if not team_member:
            return Response(
                {"success": False, "message": "Team member not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = TeamMemberSerializer(team_member, data=request.data, partial=True)
        if serializer.is_valid():
            team_member = serializer.save()
            return Response(
                {
                    "success": True,
                    "message": "Team member partially updated successfully",
                    "data": TeamMemberSerializer(team_member).data,
                },
                status=status.HTTP_200_OK,
            )
        return Response(
            {"success": False, "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    def delete(self, request, pk):
        team_member = self.get_object(pk)
        if not team_member:
            return Response(
                {"success": False, "message": "Team member not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        team_member.delete()
        return Response(
            {"success": True, "message": "Team member deleted successfully"},
            status=status.HTTP_204_NO_CONTENT,
        )
