from datetime import datetime, timezone

import jwt

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import Shipment


USER_KEY = "lab9-user-test-secret-32-bytes-minimum"
SERVICE_KEY = "lab9-order-test-secret-32-bytes-minimum"


@override_settings(
    JWT_SECRET_KEY=USER_KEY,
    ORDER_SERVICE_JWT_SECRET=SERVICE_KEY,
)
class OrderServiceSecurityTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.shipment = Shipment.objects.create(
            order_id="LAB9-ORDER-001",
            recipient_name="Test Client",
            address="123 Test Street",
            city="Casablanca",
            tracking_number="LAB9-TRACK-001",
            status="PREPARING",
        )

        self.url = "/api/shipments/order/LAB9-ORDER-001"

    def make_token(self, key=SERVICE_KEY, **overrides):
        now = int(datetime.now(timezone.utc).timestamp())

        payload = {
            "iss": "order-service",
            "sub": "order-service",
            "aud": "shipping-service",
            "scope": "shipping:status:read",
            "iat": now,
            "exp": now + 60,
        }

        payload.update(overrides)

        return jwt.encode(
            payload,
            key,
            algorithm="HS256",
            headers={"typ": "service+jwt"},
        )

    def authenticate(
        self,
        token,
        verified="SUCCESS",
        identity="CN=order-service",
    ):
        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer " + token,
            HTTP_X_MTLS_VERIFIED=verified,
            HTTP_X_MTLS_IDENTITY=identity,
        )

    def test_valid_service_token(self):
        self.authenticate(self.make_token())
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "orderId": "LAB9-ORDER-001",
            "status": "PREPARING",
        })

    def test_service_cannot_list_shipments(self):
        self.authenticate(self.make_token())
        response = self.client.get("/api/shipments")
        self.assertEqual(response.status_code, 401)

    def test_service_cannot_create_shipments(self):
        self.authenticate(self.make_token())
        response = self.client.post(
            "/api/shipments", {}, format="json"
        )
        self.assertEqual(response.status_code, 401)

    def test_service_cannot_modify_status(self):
        self.authenticate(self.make_token())

        response = self.client.patch(
            f"/api/shipments/{self.shipment.id}/status",
            {"status": "CANCELLED"},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

        self.shipment.refresh_from_db()
        self.assertEqual(self.shipment.status, "PREPARING")

    def test_wrong_signature(self):
        self.authenticate(self.make_token(key=USER_KEY))
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    def test_wrong_issuer(self):
        self.authenticate(
            self.make_token(iss="unknown-service")
        )
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    def test_wrong_audience(self):
        self.authenticate(
            self.make_token(aud="catalog-service")
        )
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    def test_wrong_subject(self):
        self.authenticate(
            self.make_token(sub="unknown-service")
        )
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    def test_wrong_scope(self):
        self.authenticate(
            self.make_token(scope="shipping:write")
        )
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    def test_expired_service_token(self):
        now = int(datetime.now(timezone.utc).timestamp())

        self.authenticate(
            self.make_token(iat=now - 120, exp=now - 60)
        )
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    def test_excessive_token_lifetime(self):
        now = int(datetime.now(timezone.utc).timestamp())

        self.authenticate(
            self.make_token(iat=now, exp=now + 3600)
        )
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    def test_string_timestamps_rejected(self):
        now = int(datetime.now(timezone.utc).timestamp())

        self.authenticate(
            self.make_token(
                iat=str(now),
                exp=str(now + 60),
            )
        )
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    def test_unknown_order(self):
        self.authenticate(self.make_token())

        response = self.client.get(
            "/api/shipments/order/UNKNOWN-ORDER"
        )
        self.assertEqual(response.status_code, 404)

    @override_settings(ORDER_SERVICE_JWT_SECRET="")
    def test_missing_service_configuration(self):
        self.authenticate(self.make_token())
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    @override_settings(ORDER_SERVICE_JWT_SECRET=USER_KEY)
    def test_shared_user_service_key_rejected(self):
        self.authenticate(self.make_token(key=USER_KEY))
        self.assertEqual(
            self.client.get(self.url).status_code, 401
        )

    def test_service_token_without_mtls_headers(self):
        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer " + self.make_token()
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_unverified_mtls_connection(self):
        self.authenticate(
            self.make_token(),
            verified="NONE",
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_invalid_mtls_identity(self):
        self.authenticate(
            self.make_token(),
            identity="CN=unknown-service",
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_missing_mtls_identity(self):
        self.authenticate(
            self.make_token(),
            identity="",
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 401)

    def test_forged_headers_from_remote_client(self):
        self.authenticate(self.make_token())
        response = self.client.get(
            self.url,
            REMOTE_ADDR="10.0.0.50",
        )
        self.assertEqual(response.status_code, 401)
