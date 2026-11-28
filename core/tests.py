from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APITestCase
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from core.services import process_referral_reward
from coupons.models import Coupon
from profiles.models import Profile

User = get_user_model()
PASSWORD = "Str0ng-pass-word!"


def signup_payload(name, **extra):
    data = {
        "email": f"{name}@example.com",
        "username": name,
        "first_name": "F",
        "last_name": "L",
        "password": PASSWORD,
        "re_password": PASSWORD,
    }
    data.update(extra)
    return data


class SignupTests(APITestCase):
    def setUp(self):
        cache.clear()

    def test_signup_creates_profile_with_referral(self):
        referrer = User.objects.create_user(username="ref", email="ref@example.com", password=PASSWORD)
        code = referrer.profile.referral_code
        self.assertTrue(code)

        resp = self.client.post(
            "/auth/users/", signup_payload("new", referral_code_input=code), format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        profile = Profile.objects.get(user__email="new@example.com")
        self.assertEqual(profile.referred_by, referrer.profile)
        self.assertTrue(profile.referral_code)

    def test_signup_with_unknown_referral_still_works(self):
        resp = self.client.post(
            "/auth/users/", signup_payload("new", referral_code_input="NOPE1234"), format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertIsNone(Profile.objects.get(user__email="new@example.com").referred_by)

    def test_password_retype_enforced(self):
        resp = self.client.post(
            "/auth/users/", signup_payload("new", re_password="different-pass-1"), format="json"
        )
        self.assertEqual(resp.status_code, 400)


class ReferralRewardTests(APITestCase):
    def test_reward_granted_once_and_not_on_activation(self):
        referrer = User.objects.create_user(username="ref", email="ref@example.com", password=PASSWORD)
        user = User.objects.create_user(username="u", email="u@example.com", password=PASSWORD)
        user.profile.referred_by = referrer.profile
        user.profile.save()

        user.is_active = True
        user.save()  # activation alone must not mint coupons
        self.assertEqual(Coupon.objects.count(), 0)

        process_referral_reward(user)
        process_referral_reward(user)
        self.assertEqual(Coupon.objects.filter(assigned_to=referrer).count(), 1)
        self.assertEqual(Coupon.objects.filter(assigned_to=user).count(), 1)


class AuthCookieTests(APITestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user(username="u", email="u@example.com", password=PASSWORD)

    def login(self):
        return self.client.post(
            "/auth/jwt/create/", {"email": "u@example.com", "password": PASSWORD}, format="json"
        )

    def test_cookie_path_covers_logout_and_logout_blacklists(self):
        resp = self.login()
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("refresh", resp.data)
        cookie = resp.cookies["refresh_token"]
        self.assertEqual(cookie["path"], "/auth/jwt/")
        self.assertTrue(cookie["httponly"])

        resp = self.client.post("/auth/jwt/blacklist/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(BlacklistedToken.objects.count(), 1)

        # The revoked token can no longer be used to refresh.
        self.client.cookies["refresh_token"] = cookie.value
        self.client.cookies["refresh_token"]["path"] = "/auth/jwt/"
        resp = self.client.post("/auth/jwt/refresh/")
        self.assertEqual(resp.status_code, 401)

    def test_logout_works_with_expired_access_token_header(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-valid-token")
        self.assertEqual(self.client.post("/auth/jwt/blacklist/").status_code, 200)

    def test_login_is_rate_limited(self):
        codes = [
            self.client.post(
                "/auth/jwt/create/", {"email": "u@example.com", "password": "wrong"}, format="json"
            ).status_code
            for _ in range(12)
        ]
        self.assertIn(429, codes)


class DefaultPermissionTests(APITestCase):
    def test_anonymous_blocked_by_default(self):
        self.assertEqual(self.client.get("/coupons/my-coupons/").status_code, 401)
        self.assertEqual(self.client.get("/orders/orders/").status_code, 401)
