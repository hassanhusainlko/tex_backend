from decimal import Decimal
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APITestCase

from coupons.models import Coupon
from team.models import TeamMember
from .models import Order

User = get_user_model()


def make_user(name, **extra):
    return User.objects.create_user(
        username=name, email=f"{name}@example.com", password="pw-123456!", **extra
    )


def make_order(user, **extra):
    defaults = dict(service_category="latex", status="pending_quote")
    defaults.update(extra)
    return Order.objects.create(user=user, **defaults)


class OrderMassAssignmentTests(APITestCase):
    def setUp(self):
        self.client_user = make_user("client")
        self.writer = TeamMember.objects.create(user=make_user("writer"), role="latex_writer")
        self.coupon = Coupon.objects.create(
            code="BIG", discount=1000, valid_to=timezone.now() + timedelta(days=1)
        )
        self.order = make_order(self.client_user, is_editable_by_client=False)
        self.client.force_authenticate(self.client_user)

    def test_client_cannot_set_protected_fields(self):
        self.order.is_editable_by_client = True
        self.order.save()
        resp = self.client.patch(
            f"/orders/orders/{self.order.id}/",
            {
                "is_editable_by_client": False,
                "assigned_to": self.writer.id,
                "applied_coupon": self.coupon.id,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.order.refresh_from_db()
        self.assertTrue(self.order.is_editable_by_client)
        self.assertIsNone(self.order.assigned_to)
        self.assertIsNone(self.order.applied_coupon)

    def test_locked_order_cannot_be_edited(self):
        resp = self.client.patch(
            f"/orders/orders/{self.order.id}/", {"priority": "urgent"}, format="json"
        )
        self.assertEqual(resp.status_code, 403)

    def test_priority_locked_after_quote(self):
        order = make_order(self.client_user, status="awaiting_token_payment")
        resp = self.client.patch(
            f"/orders/orders/{order.id}/", {"priority": "urgent"}, format="json"
        )
        self.assertEqual(resp.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.priority, "standard")

    def test_plain_create_disabled(self):
        resp = self.client.post(
            "/orders/orders/", {"service_category": "latex"}, format="json"
        )
        self.assertEqual(resp.status_code, 405)


class OrderStatusFlowTests(APITestCase):
    def setUp(self):
        self.user = make_user("client")
        self.client.force_authenticate(self.user)

    def test_approve_preview_requires_submitted_preview(self):
        order = make_order(self.user)
        resp = self.client.post(f"/orders/orders/{order.id}/approve-preview/")
        self.assertEqual(resp.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.status, "pending_quote")

    def test_approve_preview_works_on_submitted_preview(self):
        order = make_order(self.user, status="preview_submitted")
        resp = self.client.post(f"/orders/orders/{order.id}/approve-preview/")
        self.assertEqual(resp.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, "awaiting_final_payment")

    def test_request_revision_requires_submitted_preview(self):
        order = make_order(self.user, status="confirmed")
        resp = self.client.post(
            f"/orders/orders/{order.id}/request-revision/", {"message": "x"}
        )
        self.assertEqual(resp.status_code, 400)

    def test_remove_coupon_blocked_after_payment(self):
        coupon = Coupon.objects.create(
            code="C1", discount=100, valid_to=timezone.now() + timedelta(days=1)
        )
        order = make_order(
            self.user, status="confirmed", applied_coupon=coupon,
            subtotal=Decimal("1000"), discount_amount=Decimal("100"),
        )
        resp = self.client.post(f"/orders/orders/{order.id}/remove-coupon/")
        self.assertEqual(resp.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.applied_coupon, coupon)


class StaffPrivilegeTests(APITestCase):
    def setUp(self):
        self.owner = make_user("owner")
        self.order = make_order(self.owner)
        self.staff = make_user("staff", is_staff=True)
        self.admin = make_user("admin_user")
        self.admin.groups.add(Group.objects.create(name="admin"))

    def test_plain_staff_cannot_see_or_price_other_orders(self):
        self.client.force_authenticate(self.staff)
        resp = self.client.get("/orders/orders/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 0)
        resp = self.client.patch(
            f"/orders/orders/{self.order.id}/set-price/", {"subtotal": "100"}, format="json"
        )
        self.assertEqual(resp.status_code, 403)

    def test_owner_cannot_set_price(self):
        self.client.force_authenticate(self.owner)
        resp = self.client.patch(
            f"/orders/orders/{self.order.id}/set-price/", {"subtotal": "1"}, format="json"
        )
        self.assertEqual(resp.status_code, 403)

    def test_admin_group_can_set_price(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.patch(
            f"/orders/orders/{self.order.id}/set-price/", {"subtotal": "1000"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.token_amount, Decimal("300.00"))
        self.assertEqual(self.order.status, "awaiting_token_payment")


import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from .models import OrderFile

TEMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class OrderFileTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = make_user("client")
        self.order = make_order(self.user)
        self.client.force_authenticate(self.user)

    def upload(self, name, content=b"data"):
        return self.client.post(
            f"/orders/orders/{self.order.id}/upload-file/",
            {"file": SimpleUploadedFile(name, content), "file_type": "client_main_file"},
        )

    def test_html_and_svg_uploads_rejected(self):
        self.assertEqual(self.upload("evil.html", b"<script>").status_code, 400)
        self.assertEqual(self.upload("evil.svg", b"<svg onload=x>").status_code, 400)

    def test_allowed_upload_gets_random_name(self):
        resp = self.upload("My Thesis.PDF", b"%PDF-1.4")
        self.assertEqual(resp.status_code, 200, resp.data)
        stored = OrderFile.objects.get().file.name
        self.assertTrue(stored.endswith(".pdf"))
        self.assertNotIn("Thesis", stored)

    @override_settings(MAX_UPLOAD_SIZE_MB=1)
    def test_oversized_upload_rejected(self):
        self.assertEqual(self.upload("big.pdf", b"0" * (1024 * 1024 + 1)).status_code, 400)

    def test_final_file_locked_until_paid(self):
        f = OrderFile.objects.create(
            order=self.order, file=SimpleUploadedFile("final.pdf", b"%PDF"), file_type="final"
        )
        url = f"/orders/orders/{self.order.id}/download-file/{f.id}/"
        self.assertEqual(self.client.get(url).status_code, 403)
        self.order.payment_status = "paid"
        self.order.save()
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        resp.close()

    def test_order_detail_never_exposes_raw_media_url(self):
        OrderFile.objects.create(
            order=self.order, file=SimpleUploadedFile("final.pdf", b"%PDF"), file_type="final"
        )
        OrderFile.objects.create(
            order=self.order, file=SimpleUploadedFile("preview.pdf", b"%PDF"), file_type="preview"
        )
        resp = self.client.get(f"/orders/orders/{self.order.id}/")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("/media/", resp.content.decode())

        files = {f["file_type"]: f for f in resp.data["files"]}
        self.assertTrue(files["final"]["is_locked"])
        self.assertIsNone(files["final"]["download_url"])
        self.assertFalse(files["preview"]["is_locked"])
        self.assertIn("/download-file/", files["preview"]["download_url"])

        # Once fully paid the final file gets a (protected) download link that works.
        self.order.payment_status = "paid"
        self.order.save()
        final = {f["file_type"]: f for f in self.client.get(f"/orders/orders/{self.order.id}/").data["files"]}["final"]
        self.assertFalse(final["is_locked"])
        dl = self.client.get(final["download_url"])
        self.assertEqual(dl.status_code, 200)
        dl.close()

    def test_upload_response_does_not_expose_media_url(self):
        resp = self.upload("thesis.pdf", b"%PDF-1.4")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertNotIn("/media/", str(resp.data))
        self.assertIn("/download-file/", resp.data["download_url"])


class SetPriceValidationTests(APITestCase):
    def setUp(self):
        self.order = make_order(make_user("client"))
        self.client.force_authenticate(
            User.objects.create_superuser(username="su", email="su@example.com", password="pw-123456!")
        )

    def test_invalid_prices_rejected(self):
        url = f"/orders/orders/{self.order.id}/set-price/"
        for bad in ("abc", "-10", "0", ""):
            self.assertEqual(self.client.patch(url, {"subtotal": bad}, format="json").status_code, 400, bad)

    def test_discount_larger_than_subtotal_never_goes_negative(self):
        self.order.discount_amount = Decimal("500")
        self.order.save()
        resp = self.client.patch(
            f"/orders/orders/{self.order.id}/set-price/", {"subtotal": "100"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.total, Decimal("0.00"))
