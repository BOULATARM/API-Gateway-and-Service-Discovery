from datetime import datetime, timedelta, timezone

import jwt

from django.test import TestCase, override_settings
from rest_framework.test import APIClient


TEST_KEY = "lab9-test-only-secret-key-32-bytes-minimum"


@override_settings(JWT_SECRET_KEY=TEST_KEY)
class ShippingJWTSecurityTests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.url = "/api/shipments"

    def make_token(
        self,
        role="ADMIN",
        expired=False,
        key=TEST_KEY,
    ):
        now = datetime.now(timezone.utc)

        issued_at = (
            now - timedelta(hours=2)
            if expired else now
        )

        return jwt.encode(
            {
                "sub": "lab9-security-user",
                "role": role,
                "iat": issued_at,
                "exp": issued_at + timedelta(hours=1),
            },
            key,
            algorithm="HS256",
        )

    def authenticate(self, token):
        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer " + token
        )

    def test_missing_token(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_invalid_token(self):
        self.authenticate("invalid.jwt.token")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_expired_token(self):
        self.authenticate(self.make_token(expired=True))
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_invalid_signature(self):
        self.authenticate(
            self.make_token(
                key="different-test-signing-key-32-bytes"
            )
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_customer_forbidden(self):
        self.authenticate(
            self.make_token(role="CUSTOMER")
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_authorized(self):
        self.authenticate(self.make_token())
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_all_endpoints_require_authentication(self):
        requests = [
            ("get", self.url),
            ("post", self.url),
            ("get", self.url + "/order/test-order"),
            ("patch", self.url + "/test-id/status"),
        ]

        for method, url in requests:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 401)

    def test_customer_cannot_modify_shipments(self):
        self.authenticate(
            self.make_token(role="CUSTOMER")
        )

        response = self.client.post(
            self.url, {}, format="json"
        )
        self.assertEqual(response.status_code, 403)

        response = self.client.patch(
            self.url + "/test-id/status",
            {"status": "CANCELLED"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
