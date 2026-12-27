import base64
import secrets

from datetime import timedelta
from urllib.parse import urlencode

from django.test import TestCase
from django.utils import timezone

from oauth2_provider.models import (
    get_application_model,
    get_access_token_model,
)


Application = get_application_model()
AccessToken = get_access_token_model()


class OAuth2IntrospectionTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.credentials = {}

        for client_id in [
            "accounting-client",
            "inventory-client",
            "supplier-client",
            "payments-resource-server",
            "inventory-resource-server",
            "catalog-resource-server",
        ]:
            secret = secrets.token_urlsafe(32)

            Application.objects.create(
                name=client_id,
                client_id=client_id,
                client_secret=secret,
                client_type=Application.CLIENT_CONFIDENTIAL,
                authorization_grant_type=(
                    Application.GRANT_CLIENT_CREDENTIALS
                ),
            )

            cls.credentials[client_id] = secret

    def basic(self, client_id, secret=None):
        if secret is None:
            secret = self.credentials[client_id]

        encoded = base64.b64encode(
            f"{client_id}:{secret}".encode()
        ).decode()

        return "Basic " + encoded

    def issue_token(self, client_id, scope):
        response = self.client.post(
            "/oauth/token/",
            urlencode({
                "grant_type": "client_credentials",
                "scope": scope,
            }),
            content_type=(
                "application/x-www-form-urlencoded"
            ),
            HTTP_AUTHORIZATION=self.basic(client_id),
        )

        self.assertEqual(response.status_code, 200)

        return response.json()["access_token"]

    def introspect(
        self, token, server="payments-resource-server",
        secret=None
    ):
        return self.client.post(
            "/oauth/introspect/",
            urlencode({"token": token}),
            content_type=(
                "application/x-www-form-urlencoded"
            ),
            HTTP_AUTHORIZATION=self.basic(server, secret),
        )

    def assert_inactive(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"active": False}
        )

    def test_payment_valid_token(self):
        token = self.issue_token(
            "accounting-client", "payments:read"
        )

        response = self.introspect(token)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertTrue(data["active"])
        self.assertEqual(
            data["client_id"], "accounting-client"
        )
        self.assertEqual(data["scope"], "payments:read")
        self.assertEqual(data["token_type"], "Bearer")
        self.assertGreater(
            data["exp"], int(timezone.now().timestamp())
        )

        self.assertNotIn("client_secret", data)
        self.assertNotIn("access_token", data)

    def test_inventory_valid_token(self):
        token = self.issue_token(
            "inventory-client",
            "inventory:read inventory:write"
        )

        response = self.introspect(
            token, "inventory-resource-server"
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["active"])

        self.assertEqual(
            set(response.json()["scope"].split()),
            {"inventory:read", "inventory:write"}
        )

    def test_catalog_valid_token(self):
        token = self.issue_token(
            "supplier-client", "products:write"
        )

        response = self.introspect(
            token, "catalog-resource-server"
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["active"])
        self.assertEqual(
            response.json()["scope"], "products:write"
        )

    def test_payment_cannot_introspect_inventory(self):
        token = self.issue_token(
            "inventory-client", "inventory:read"
        )

        self.assert_inactive(self.introspect(token))

    def test_inventory_cannot_introspect_supplier(self):
        token = self.issue_token(
            "supplier-client", "products:write"
        )

        self.assert_inactive(
            self.introspect(
                token, "inventory-resource-server"
            )
        )

    def test_unknown_token(self):
        self.assert_inactive(
            self.introspect(secrets.token_urlsafe(32))
        )

    def test_expired_token(self):
        token = self.issue_token(
            "accounting-client", "payments:read"
        )

        AccessToken.objects.filter(token=token).update(
            expires=timezone.now() - timedelta(seconds=1)
        )

        self.assert_inactive(self.introspect(token))

    def test_revoked_token(self):
        token = self.issue_token(
            "accounting-client", "payments:read"
        )

        AccessToken.objects.get(token=token).revoke()

        self.assert_inactive(self.introspect(token))

    def test_missing_authentication(self):
        response = self.client.post(
            "/oauth/introspect/",
            urlencode({"token": "example"}),
            content_type=(
                "application/x-www-form-urlencoded"
            ),
        )

        self.assertEqual(response.status_code, 401)

    def test_wrong_resource_server_secret(self):
        response = self.introspect(
            "example", secret="wrong-secret"
        )

        self.assertEqual(response.status_code, 401)

    def test_external_client_cannot_introspect(self):
        token = self.issue_token(
            "accounting-client", "payments:read"
        )

        response = self.introspect(
            token, "accounting-client"
        )

        self.assertEqual(response.status_code, 401)

    def test_bearer_authentication_rejected(self):
        token = self.issue_token(
            "accounting-client", "payments:read"
        )

        response = self.client.post(
            "/oauth/introspect/",
            urlencode({"token": token}),
            content_type=(
                "application/x-www-form-urlencoded"
            ),
            HTTP_AUTHORIZATION="Bearer " + token,
        )

        self.assertEqual(response.status_code, 401)

    def test_missing_token(self):
        response = self.client.post(
            "/oauth/introspect/",
            "",
            content_type=(
                "application/x-www-form-urlencoded"
            ),
            HTTP_AUTHORIZATION=self.basic(
                "payments-resource-server"
            ),
        )

        self.assertEqual(response.status_code, 400)

    def test_empty_token(self):
        response = self.introspect("")
        self.assertEqual(response.status_code, 400)

    def test_get_not_allowed(self):
        response = self.client.get(
            "/oauth/introspect/",
            HTTP_AUTHORIZATION=self.basic(
                "payments-resource-server"
            ),
        )

        self.assertEqual(response.status_code, 405)

    def test_resource_server_cannot_issue_token(self):
        response = self.client.post(
            "/oauth/token/",
            urlencode({
                "grant_type": "client_credentials",
                "scope": "payments:read",
            }),
            content_type=(
                "application/x-www-form-urlencoded"
            ),
            HTTP_AUTHORIZATION=self.basic(
                "payments-resource-server"
            ),
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(AccessToken.objects.count(), 0)

    def test_cache_headers(self):
        token = self.issue_token(
            "accounting-client", "payments:read"
        )

        response = self.introspect(token)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Cache-Control"], "no-store"
        )
        self.assertEqual(response["Pragma"], "no-cache")

    def test_modified_scope_rejected(self):
        token = self.issue_token(
            "accounting-client", "payments:read"
        )

        AccessToken.objects.filter(token=token).update(
            scope="inventory:write"
        )

        self.assert_inactive(
            self.introspect(
                token, "inventory-resource-server"
            )
        )

    def test_explicit_resource_rejected(self):
        token = self.issue_token(
            "accounting-client", "payments:read"
        )

        AccessToken.objects.filter(token=token).update(
            resource=["https://example.test/payments"]
        )

        self.assert_inactive(self.introspect(token))

    def test_duplicate_token_parameter(self):
        response = self.client.post(
            "/oauth/introspect/",
            urlencode([
                ("token", "first"),
                ("token", "second"),
            ]),
            content_type=(
                "application/x-www-form-urlencoded"
            ),
            HTTP_AUTHORIZATION=self.basic(
                "payments-resource-server"
            ),
        )

        self.assertEqual(response.status_code, 400)


    def test_null_character_token(self):
        self.assert_inactive(
            self.introspect("abc\x00def")
        )

    def test_unicode_token(self):
        self.assert_inactive(
            self.introspect("invalid-\u00e9-token")
        )

    def test_oversized_token(self):
        self.assert_inactive(
            self.introspect("x" * 4097)
        )

    def test_whitespace_token(self):
        self.assert_inactive(
            self.introspect("   ")
        )

    def test_control_character_token(self):
        self.assert_inactive(
            self.introspect("abc\ndef")
        )
