import base64
import secrets
from urllib.parse import urlencode

from django.test import TestCase
from oauth2_provider.models import (
    get_application_model,
    get_access_token_model,
)


Application = get_application_model()
AccessToken = get_access_token_model()


class OAuth2ClientCredentialsTests(TestCase):

    def setUp(self):
        self.url = "/oauth/token/"
        self.credentials = {}

        for client_id in [
            "accounting-client",
            "inventory-client",
            "supplier-client",
            "unknown-client",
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

            self.credentials[client_id] = secret

    def request_token(
        self, client_id, scope=None,
        secret=None, grant_type="client_credentials"
    ):
        if secret is None:
            secret = self.credentials[client_id]

        basic = base64.b64encode(
            f"{client_id}:{secret}".encode()
        ).decode()

        data = {"grant_type": grant_type}

        if scope is not None:
            data["scope"] = scope

        return self.client.post(
            self.url,
            urlencode(data),
            content_type="application/x-www-form-urlencoded",
            HTTP_AUTHORIZATION="Basic " + basic,
        )

    def assert_token(self, response, scopes):
        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIn("access_token", data)
        self.assertEqual(data["token_type"], "Bearer")
        self.assertEqual(data["expires_in"], 300)
        self.assertEqual(
            set(data["scope"].split()), set(scopes)
        )
        self.assertNotIn("refresh_token", data)

        token = AccessToken.objects.get(
            token=data["access_token"]
        )

        self.assertEqual(
            set(token.scope.split()), set(scopes)
        )

        return token

    def test_accounting_allowed(self):
        response = self.request_token(
            "accounting-client", "payments:read"
        )
        self.assert_token(response, {"payments:read"})

    def test_inventory_read_write_allowed(self):
        response = self.request_token(
            "inventory-client",
            "inventory:read inventory:write"
        )
        self.assert_token(
            response,
            {"inventory:read", "inventory:write"}
        )

    def test_supplier_allowed(self):
        response = self.request_token(
            "supplier-client", "products:write"
        )
        self.assert_token(response, {"products:write"})

    def test_accounting_cannot_write_inventory(self):
        response = self.request_token(
            "accounting-client", "inventory:write"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["error"], "invalid_scope"
        )
        self.assertEqual(AccessToken.objects.count(), 0)

    def test_inventory_cannot_read_payments(self):
        response = self.request_token(
            "inventory-client", "payments:read"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["error"], "invalid_scope"
        )

    def test_supplier_cannot_read_payments(self):
        response = self.request_token(
            "supplier-client", "payments:read"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["error"], "invalid_scope"
        )

    def test_mixed_allowed_and_forbidden_scopes(self):
        response = self.request_token(
            "accounting-client",
            "payments:read inventory:write"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AccessToken.objects.count(), 0)

    def test_invalid_client_secret(self):
        response = self.request_token(
            "accounting-client",
            "payments:read",
            secret="invalid-secret"
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json()["error"], "invalid_client"
        )

    def test_unregistered_client(self):
        response = self.request_token(
            "not-registered",
            "payments:read",
            secret="invalid-secret"
        )
        self.assertEqual(response.status_code, 401)

    def test_unknown_client_not_authorized(self):
        response = self.request_token(
            "unknown-client", "payments:read"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AccessToken.objects.count(), 0)

    def test_missing_scope(self):
        response = self.request_token("accounting-client")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AccessToken.objects.count(), 0)

    def test_empty_scope(self):
        response = self.request_token(
            "accounting-client", ""
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AccessToken.objects.count(), 0)

    def test_unsupported_scope(self):
        response = self.request_token(
            "accounting-client", "payments:write"
        )
        self.assertEqual(response.status_code, 400)

    def test_password_grant_rejected(self):
        response = self.request_token(
            "accounting-client",
            "payments:read",
            grant_type="password"
        )
        self.assertIn(response.status_code, [400, 401])
        self.assertEqual(AccessToken.objects.count(), 0)

    def test_public_client_rejected(self):
        Application.objects.filter(
            client_id="accounting-client"
        ).update(
            client_type=Application.CLIENT_PUBLIC
        )

        response = self.request_token(
            "accounting-client", "payments:read"
        )

        self.assertIn(response.status_code, [400, 401])
        self.assertEqual(AccessToken.objects.count(), 0)

    def test_client_secret_is_hashed(self):
        application = Application.objects.get(
            client_id="accounting-client"
        )

        self.assertNotEqual(
            application.client_secret,
            self.credentials["accounting-client"]
        )

        self.assertTrue(application.hash_client_secret)

    def test_oauth_token_cannot_access_user_profile(self):
        response = self.request_token(
            "accounting-client", "payments:read"
        )

        self.assertEqual(response.status_code, 200)

        token = response.json()["access_token"]

        profile = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION="Bearer " + token
        )

        self.assertEqual(profile.status_code, 401)
