from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from .models import Quote, LatexQuote

User = get_user_model()


class QuoteSecurityTests(APITestCase):
    def setUp(self):
        self.quote = Quote.objects.create(name="A", email="a@example.com", service_category="latex")

    def test_anonymous_cannot_delete_list_or_read(self):
        self.assertIn(self.client.delete(f"/quotes/{self.quote.id}/").status_code, (404, 405))
        self.assertIn(self.client.delete(f"/quotes/{self.quote.token}/").status_code, (404, 405))
        self.assertIn(self.client.get(f"/quotes/{self.quote.token}/").status_code, (404, 405))
        self.assertTrue(Quote.objects.filter(pk=self.quote.pk).exists())

    def test_request_quote_validates_service_details(self):
        resp = self.client.post(
            "/quotes/request-quote/",
            {"name": "B", "email": "b@example.com", "service_category": "latex",
             "service_details": {"id": 999, "bogus": 1}},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_request_quote_ignores_unknown_keys_and_returns_token(self):
        resp = self.client.post(
            "/quotes/request-quote/",
            {"name": "B", "email": "b@example.com", "service_category": "latex",
             "service_details": {"conversion_type": "pdf_to_latex", "id": 999}},
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertIn("token", resp.data)
        self.assertNotEqual(LatexQuote.objects.get().id, 999)

    def test_upload_by_int_id_not_possible(self):
        f = SimpleUploadedFile("a.pdf", b"%PDF-1.4", content_type="application/pdf")
        resp = self.client.post(f"/quotes/{self.quote.id}/upload-file/", {"file": f})
        self.assertEqual(resp.status_code, 404)

    def test_set_price_requires_admin(self):
        user = User.objects.create_user(username="u", email="u@example.com", password="pw-123456!", is_staff=True)
        self.client.force_authenticate(user)
        resp = self.client.patch(
            f"/quotes/{self.quote.token}/set-price/", {"estimated_price": "10"}, format="json"
        )
        self.assertEqual(resp.status_code, 403)

    def test_set_price_rejects_bad_value(self):
        admin = User.objects.create_superuser(username="su", email="su@example.com", password="pw-123456!")
        self.client.force_authenticate(admin)
        resp = self.client.patch(
            f"/quotes/{self.quote.token}/set-price/", {"estimated_price": "-5"}, format="json"
        )
        self.assertEqual(resp.status_code, 400)
