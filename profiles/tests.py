from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import Profile

User = get_user_model()

PROFILE = {"user_type": "research", "mobile_number": "9876543210",
           "whatsapp_number": "9876543210", "country": "India"}


class ProfileFlowTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="u", email="u@example.com", password="pw-123456!")
        self.client.force_authenticate(self.user)

    def test_post_completes_auto_created_profile_once(self):
        self.assertTrue(Profile.objects.filter(user=self.user).exists())  # created by signal
        resp = self.client.post("/profile/me/", PROFILE, format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data["user_type"], "research")
        self.assertEqual(self.client.post("/profile/me/", PROFILE, format="json").status_code, 400)

    def test_post_applies_referral_but_not_self_referral(self):
        own_code = self.user.profile.referral_code
        self.client.post("/profile/me/", {**PROFILE, "referral_code_input": own_code}, format="json")
        self.assertIsNone(Profile.objects.get(user=self.user).referred_by)

    def test_missing_profile_returns_404_not_500(self):
        Profile.objects.filter(user=self.user).delete()
        self.assertEqual(self.client.get("/profile/me/").status_code, 404)
        self.assertEqual(self.client.patch("/profile/me/", {"country": "X"}).status_code, 404)
        self.assertEqual(self.client.put("/profile/me/", PROFILE).status_code, 404)
