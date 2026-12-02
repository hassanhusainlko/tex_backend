import base64
import hashlib
import hmac
import json
import time
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from coupons.models import Coupon, CouponUsage
from orders.models import Order
from .models import Payment

User = get_user_model()
SECRET = "test-webhook-secret"


def make_user(name):
    return User.objects.create_user(
        username=name, email=f"{name}@example.com", password="pw-123456!"
    )


def priced_order(user, status="awaiting_token_payment", **extra):
    return Order.objects.create(
        user=user, service_category="latex", status=status,
        subtotal=Decimal("1000.00"), total=Decimal("1000.00"),
        token_amount=Decimal("300.00"), remaining_amount=Decimal("700.00"), **extra
    )


def gateway_ok():
    resp = mock.Mock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = {"payment_session_id": "sess_123"}
    return resp


@override_settings(CASHFREE_SECRET_KEY=SECRET)
class CreatePaymentTests(APITestCase):
    def setUp(self):
        self.owner = make_user("owner")
        self.other = make_user("other")
        self.order = priced_order(self.owner)

    @mock.patch("payments.views.requests.post")
    def test_other_user_gets_404(self, post):
        self.client.force_authenticate(self.other)
        resp = self.client.post(f"/payments/create/{self.order.id}/", {"payment_type": "token"})
        self.assertEqual(resp.status_code, 404)
        post.assert_not_called()
        self.assertFalse(Payment.objects.exists())

    def test_anonymous_rejected(self):
        resp = self.client.post(f"/payments/create/{self.order.id}/", {"payment_type": "token"})
        self.assertEqual(resp.status_code, 401)

    @mock.patch("payments.views.requests.post")
    def test_final_payment_before_preview_approved_rejected(self, post):
        self.client.force_authenticate(self.owner)
        resp = self.client.post(f"/payments/create/{self.order.id}/", {"payment_type": "final"})
        self.assertEqual(resp.status_code, 400)
        post.assert_not_called()

    @mock.patch("payments.views.requests.post", return_value=gateway_ok())
    def test_owner_token_payment_creates_unique_gateway_id(self, post):
        self.client.force_authenticate(self.owner)
        r1 = self.client.post(f"/payments/create/{self.order.id}/", {"payment_type": "token"})
        r2 = self.client.post(f"/payments/create/{self.order.id}/", {"payment_type": "token"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.data["payment_session_id"], "sess_123")
        self.assertEqual(r1.data["order_id"], self.order.id)
        self.assertNotEqual(r1.data["gateway_order_id"], r2.data["gateway_order_id"])
        self.assertEqual(Payment.objects.filter(amount=Decimal("300.00")).count(), 2)
        self.assertIn("timeout", post.call_args.kwargs)

    @mock.patch("payments.views.requests.post")
    def test_gateway_failure_returns_502_and_stores_nothing(self, post):
        import requests
        post.side_effect = requests.ConnectionError("down")
        self.client.force_authenticate(self.owner)
        resp = self.client.post(f"/payments/create/{self.order.id}/", {"payment_type": "token"})
        self.assertEqual(resp.status_code, 502)
        self.assertFalse(Payment.objects.exists())


@override_settings(CASHFREE_SECRET_KEY=SECRET)
class WebhookTests(APITestCase):
    def setUp(self):
        self.user = make_user("owner")
        self.coupon = Coupon.objects.create(
            code="SAVE", discount=100, valid_to=timezone.now() + timedelta(days=1)
        )
        self.order = priced_order(
            self.user, applied_coupon=self.coupon, discount_amount=Decimal("100.00")
        )
        self.payment = Payment.objects.create(
            order=self.order, payment_type="token", amount=Decimal("300.00"),
            gateway_order_id="order_1_token_abc",
        )

    def send(self, amount="300.00", ts=None, event="PAYMENT_SUCCESS_WEBHOOK", sign=True):
        body = json.dumps({
            "type": event,
            "data": {
                "order": {"order_id": "order_1_token_abc"},
                "payment": {"cf_payment_id": 555, "payment_amount": amount},
            },
        })
        ts = str(ts if ts is not None else int(time.time() * 1000))
        sig = base64.b64encode(
            hmac.new(SECRET.encode(), (ts + body).encode(), hashlib.sha256).digest()
        ).decode()
        headers = {"x-webhook-timestamp": ts, "x-webhook-signature": sig if sign else "bad"}
        return self.client.post(
            "/payments/webhook/", body, content_type="application/json", headers=headers
        )

    def test_valid_webhook_confirms_order(self):
        resp = self.send()
        self.assertEqual(resp.status_code, 200)
        self.order.refresh_from_db()
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "success")
        self.assertEqual(self.order.status, "confirmed")
        self.assertEqual(self.order.payment_status, "partially_paid")
        self.assertEqual(CouponUsage.objects.get().discount_applied, Decimal("100.00"))

    def test_bad_signature_rejected(self):
        self.assertEqual(self.send(sign=False).status_code, 400)

    def test_stale_timestamp_rejected(self):
        old = int((time.time() - 3600) * 1000)
        self.assertEqual(self.send(ts=old).status_code, 400)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "created")

    def test_amount_mismatch_rejected(self):
        resp = self.send(amount="1.00")
        self.assertEqual(resp.status_code, 400)
        self.order.refresh_from_db()
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "failed")
        self.assertEqual(self.order.status, "awaiting_token_payment")

    def test_replayed_webhook_is_idempotent(self):
        self.send()
        self.order.status = "delivered"
        self.order.save()
        resp = self.send()
        self.assertEqual(resp.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "delivered")
        self.assertEqual(CouponUsage.objects.count(), 1)


@override_settings(CASHFREE_SECRET_KEY=SECRET)
class ReferralOnPaymentTests(WebhookTests):
    def test_referral_reward_granted_on_first_token_payment(self):
        referrer = make_user("referrer")
        self.user.profile.referred_by = referrer.profile
        self.user.profile.save()
        before = Coupon.objects.count()
        self.send()
        self.send()  # replay must not mint again
        self.assertEqual(Coupon.objects.count(), before + 2)
        self.assertTrue(Coupon.objects.filter(assigned_to=referrer, coupon_type="referral").exists())


def gateway_payments(*attempts):
    resp = mock.Mock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = list(attempts)
    return resp


@override_settings(CASHFREE_SECRET_KEY=SECRET)
class VerifyPaymentTests(APITestCase):
    def setUp(self):
        self.user = make_user("owner")
        self.coupon = Coupon.objects.create(
            code="SAVE2", discount=100, valid_to=timezone.now() + timedelta(days=1)
        )
        self.order = priced_order(
            self.user, applied_coupon=self.coupon, discount_amount=Decimal("100.00")
        )
        self.payment = Payment.objects.create(
            order=self.order, payment_type="token", amount=Decimal("300.00"),
            gateway_order_id="order_1_token_abc",
        )
        self.url = "/payments/verify/order_1_token_abc/"
        self.client.force_authenticate(self.user)

    @mock.patch("payments.views.requests.get")
    def test_success_confirms_order_and_stores_transaction_id(self, get):
        get.return_value = gateway_payments(
            {"cf_payment_id": 12345, "payment_status": "SUCCESS", "payment_amount": 300.0}
        )
        resp = self.client.post(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["result"], "success")
        self.assertEqual(resp.data["transaction_id"], "12345")
        self.assertEqual(resp.data["order_status"], "confirmed")
        self.assertTrue(get.call_args.args[0].endswith("/order_1_token_abc/payments"))
        self.assertIn("x-api-version", get.call_args.kwargs["headers"])

    @mock.patch("payments.views.requests.get")
    def test_not_paid_yet_leaves_payment_pending(self, get):
        get.return_value = gateway_payments(
            {"cf_payment_id": 1, "payment_status": "USER_DROPPED", "payment_amount": 300.0}
        )
        resp = self.client.post(self.url)
        self.assertEqual(resp.data["result"], "not_paid")
        self.assertEqual(resp.data["gateway_status"], "USER_DROPPED")
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, "created")

    @mock.patch("payments.views.requests.get")
    def test_amount_mismatch_not_confirmed(self, get):
        get.return_value = gateway_payments(
            {"cf_payment_id": 9, "payment_status": "SUCCESS", "payment_amount": 1.0}
        )
        resp = self.client.post(self.url)
        self.assertEqual(resp.data["result"], "amount_mismatch")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "awaiting_token_payment")

    @mock.patch("payments.views.requests.get")
    def test_other_user_cannot_verify(self, get):
        self.client.force_authenticate(make_user("intruder"))
        self.assertEqual(self.client.post(self.url).status_code, 404)
        get.assert_not_called()

    @mock.patch("payments.views.requests.get")
    def test_verify_then_webhook_processes_once(self, get):
        get.return_value = gateway_payments(
            {"cf_payment_id": 777, "payment_status": "SUCCESS", "payment_amount": 300.0}
        )
        self.client.post(self.url)
        self.client.post(self.url)  # repeat verify: no gateway call, no double processing

        body = json.dumps({
            "type": "PAYMENT_SUCCESS_WEBHOOK",
            "data": {"order": {"order_id": "order_1_token_abc"},
                     "payment": {"cf_payment_id": 777, "payment_amount": "300.00"}},
        })
        ts = str(int(time.time() * 1000))
        sig = base64.b64encode(hmac.new(SECRET.encode(), (ts + body).encode(), hashlib.sha256).digest()).decode()
        self.client.force_authenticate(None)
        resp = self.client.post("/payments/webhook/", body, content_type="application/json",
                                headers={"x-webhook-timestamp": ts, "x-webhook-signature": sig})
        self.assertEqual(resp.data, {"status": "already processed"})
        self.assertEqual(get.call_count, 1)
        self.assertEqual(CouponUsage.objects.count(), 1)

    @override_settings(CASHFREE_RETURN_URL="https://app/dashboard/payment/return",
                       CASHFREE_NOTIFY_URL="https://api/payments/webhook/")
    @mock.patch("payments.views.requests.post", return_value=gateway_ok())
    def test_create_sends_return_and_notify_urls(self, post):
        resp = self.client.post(f"/payments/create/{self.order.id}/", {"payment_type": "token"})
        self.assertEqual(resp.status_code, 200)
        meta = post.call_args.kwargs["json"]["order_meta"]
        gateway_id = resp.data["gateway_order_id"]
        self.assertEqual(
            meta["return_url"],
            f"https://app/dashboard/payment/return?order_id={self.order.id}&type=token&cf_order_id={gateway_id}",
        )
        self.assertEqual(meta["notify_url"], "https://api/payments/webhook/")
