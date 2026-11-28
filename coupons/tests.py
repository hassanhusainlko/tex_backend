from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from orders.models import Order
from .models import Coupon

User = get_user_model()


def make_user(name, **extra):
    return User.objects.create_user(username=name, email=f"{name}@example.com", password="pw-123456!", **extra)


def make_coupon(code, **extra):
    defaults = dict(discount=100, valid_to=timezone.now() + timedelta(days=5))
    defaults.update(extra)
    return Coupon.objects.create(code=code, **defaults)


class CouponPrivacyTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.alice = make_user("alice")
        self.bob = make_user("bob")
        self.alice_coupon = make_coupon("ALICEONLY", assigned_to=self.alice)
        self.client.force_authenticate(self.bob)

    def test_cannot_view_someone_elses_coupon(self):
        self.assertEqual(self.client.get("/coupons/ALICEONLY/").status_code, 404)

    def test_can_view_public_and_own_coupon(self):
        make_coupon("PUBLIC")
        self.assertEqual(self.client.get("/coupons/PUBLIC/").status_code, 200)
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.get("/coupons/ALICEONLY/").status_code, 200)

    def test_validate_gives_same_error_for_missing_and_foreign_codes(self):
        foreign = self.client.post("/coupons/validate/", {"code": "ALICEONLY", "order_amount": "5000"})
        missing = self.client.post("/coupons/validate/", {"code": "DOESNOTEXIST", "order_amount": "5000"})
        self.assertEqual(foreign.status_code, 400)
        self.assertEqual(foreign.data, missing.data)


class CreateCouponRouteTests(APITestCase):
    def setUp(self):
        cache.clear()

    def payload(self):
        return {"code": "NEW10", "coupon_type": "fixed", "discount": "10",
                "valid_to": (timezone.now() + timedelta(days=1)).isoformat()}

    def test_create_route_reachable_for_admin(self):
        self.client.force_authenticate(User.objects.create_superuser(username="su", email="su@example.com", password="pw-123456!"))
        self.assertEqual(self.client.post("/coupons/create/", self.payload()).status_code, 201)

    def test_create_forbidden_for_plain_staff(self):
        self.client.force_authenticate(make_user("staff", is_staff=True))
        self.assertEqual(self.client.post("/coupons/create/", self.payload()).status_code, 403)


class CouponReservationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user("u")
        self.coupon = make_coupon("ONCE", usage_limit=1, per_user_limit=1)
        self.client.force_authenticate(self.user)

    def order(self):
        return Order.objects.create(
            user=self.user, service_category="latex", status="awaiting_token_payment",
            subtotal=Decimal("1000"), total=Decimal("1000"),
        )

    def test_single_use_coupon_cannot_be_applied_to_two_unpaid_orders(self):
        a, b = self.order(), self.order()
        r1 = self.client.post(f"/orders/orders/{a.id}/apply-coupon/", {"code": "ONCE"})
        self.assertEqual(r1.status_code, 200, r1.data)
        r2 = self.client.post(f"/orders/orders/{b.id}/apply-coupon/", {"code": "ONCE"})
        self.assertEqual(r2.status_code, 400)

        # Freed up again once removed from the first order.
        self.client.post(f"/orders/orders/{a.id}/remove-coupon/")
        r3 = self.client.post(f"/orders/orders/{b.id}/apply-coupon/", {"code": "ONCE"})
        self.assertEqual(r3.status_code, 200, r3.data)
