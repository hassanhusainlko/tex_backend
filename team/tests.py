from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import TeamMember

User = get_user_model()


class TeamPermissionTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", email="u@example.com", password="pw-123456!")
        self.member = TeamMember.objects.create(
            user=User.objects.create_user(username="w", email="w@example.com", password="pw-123456!"),
            role="latex_writer",
        )
        self.admin = User.objects.create_superuser(username="su", email="su@example.com", password="pw-123456!")

    def test_regular_user_forbidden(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get("/team/").status_code, 403)
        self.assertEqual(
            self.client.post("/team/", {"user": self.user.id, "role": "latex_writer"}).status_code, 403
        )
        self.assertEqual(self.client.delete(f"/team/{self.member.id}/").status_code, 403)
        self.assertTrue(TeamMember.objects.filter(pk=self.member.pk).exists())

    def test_admin_can_list_and_create(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get("/team/?status=active")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)
        resp = self.client.post("/team/", {"user": self.user.id, "role": "data_analyst"})
        self.assertEqual(resp.status_code, 201)
        resp = self.client.get(f"/team/{self.member.id}/")
        self.assertEqual(resp.status_code, 200)
