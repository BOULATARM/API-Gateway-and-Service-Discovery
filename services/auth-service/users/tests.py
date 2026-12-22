from unittest.mock import patch

from django.db import transaction
from django.test import TestCase
from rest_framework.test import APIClient

from .models import User
from .kafka_producer import publish_user_created


class AuthKafkaTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.payload = {
            "name": "LAB8 Test User",
            "email": "lab8-test@example.com",
            "password": "Lab8SecurePassword2026!"
        }

        self.register_url = "/api/auth/register/"
        self.login_url = "/api/auth/login/"
        self.profile_url = "/api/auth/me/"

    def register_user(self):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                self.register_url,
                self.payload,
                format="json"
            )

    @patch("users.kafka_producer.publish_event")
    def test_registration_publishes_user_created(self, publish):
        response = self.register_user()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.count(), 1)
        publish.assert_called_once()

        event = publish.call_args.args[0]
        user = User.objects.get(email=self.payload["email"])

        self.assertEqual(event["schemaVersion"], 1)
        self.assertEqual(event["eventType"], "UserCreated")
        self.assertEqual(event["source"], "auth-service")
        self.assertEqual(event["aggregateType"], "User")
        self.assertEqual(event["aggregateId"], str(user.id))
        self.assertIsNone(event["data"]["before"])
        self.assertEqual(
            event["data"]["after"]["id"],
            str(user.id)
        )
        self.assertEqual(
            event["data"]["after"]["role"],
            "CUSTOMER"
        )

    @patch("users.kafka_producer.publish_event")
    def test_duplicate_registration_does_not_publish(self, publish):
        self.assertEqual(self.register_user().status_code, 201)
        publish.reset_mock()

        response = self.register_user()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 1)
        publish.assert_not_called()

    @patch("users.kafka_producer.publish_event")
    def test_login_does_not_publish(self, publish):
        self.assertEqual(self.register_user().status_code, 201)
        publish.reset_mock()

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                self.login_url,
                {
                    "email": self.payload["email"],
                    "password": self.payload["password"]
                },
                format="json"
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access_token", response.data)
        publish.assert_not_called()

    @patch("users.kafka_producer.publish_event")
    def test_unauthenticated_profile_does_not_publish(self, publish):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, 401)
        publish.assert_not_called()

    @patch("users.kafka_producer.publish_event")
    def test_event_excludes_sensitive_fields(self, publish):
        self.assertEqual(self.register_user().status_code, 201)

        event = publish.call_args.args[0]
        snapshot = event["data"]["after"]

        self.assertEqual(
            set(snapshot.keys()),
            {"id", "role", "createdAt"}
        )

        for field in [
            "password",
            "password_hash",
            "email",
            "name",
            "token"
        ]:
            self.assertNotIn(field, snapshot)

    @patch("users.kafka_producer.publish_event")
    def test_rollback_does_not_publish(self, publish):
        self.assertEqual(self.register_user().status_code, 201)
        publish.reset_mock()

        user = User.objects.get(email=self.payload["email"])
        original_role = user.role

        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(RuntimeError):
                with transaction.atomic():
                    user.role = "ADMIN"
                    user.save(update_fields=["role"])

                    publish_user_created(user)

                    publish.assert_not_called()

                    raise RuntimeError("Simulated rollback")

        user.refresh_from_db()

        self.assertEqual(user.role, original_role)
        publish.assert_not_called()


class AuthJWTIntegrationTests(TestCase):

    def setUp(self):
        from django.contrib.auth.hashers import make_password

        self.client = APIClient()
        self.password = "Lab8SecurePassword2026!"

        self.user = User.objects.create(
            name="JWT Integration User",
            email="jwt-integration@example.com",
            password_hash=make_password(self.password),
            role="CUSTOMER"
        )

    def login(self):
        response = self.client.post(
            "/api/auth/login/",
            {
                "email": self.user.email,
                "password": self.password
            },
            format="json"
        )

        self.assertEqual(response.status_code, 200)
        return response.data["access_token"]

    def decode_token(self, token):
        import jwt
        from django.conf import settings

        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=["HS256"],
            options={
                "require": ["sub", "role", "iat", "exp"]
            }
        )

    def test_customer_token_contains_role(self):
        token = self.login()
        payload = self.decode_token(token)

        self.assertEqual(payload["sub"], str(self.user.id))
        self.assertEqual(payload["role"], "CUSTOMER")

    def test_admin_token_contains_role(self):
        self.user.role = "ADMIN"
        self.user.save(update_fields=["role"])

        token = self.login()
        payload = self.decode_token(token)

        self.assertEqual(payload["role"], "ADMIN")

    def test_catalog_base64_key_compatibility(self):
        import base64
        import jwt
        from django.conf import settings

        token = self.login()

        catalog_secret = base64.b64encode(
            settings.SECRET_KEY.encode("utf-8")
        ).decode("ascii")

        catalog_key = base64.b64decode(
            catalog_secret,
            validate=True
        )

        self.assertGreaterEqual(len(catalog_key), 32)

        payload = jwt.decode(
            token,
            catalog_key,
            algorithms=["HS256"]
        )

        self.assertEqual(payload["sub"], str(self.user.id))
        self.assertEqual(payload["role"], "CUSTOMER")

    def test_profile_accepts_new_jwt(self):
        token = self.login()

        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer " + token
        )

        response = self.client.get("/api/auth/me/")

        self.assertEqual(response.status_code, 200)


class AuthRegistrationConflictTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.payload = {
            "name": "Concurrent User",
            "email": "concurrent@example.com",
            "password": "Lab8SecurePassword2026!"
        }

    @patch("users.kafka_producer.publish_event")
    def test_duplicate_conflict_after_validation(self, publish):
        from django.db import IntegrityError
        from django.contrib.auth.hashers import make_password

        User.objects.create(
            name="Existing User",
            email=self.payload["email"],
            password_hash=make_password(self.payload["password"]),
            role="CUSTOMER"
        )

        with patch(
            "users.serializers.RegisterSerializer.validate_email",
            return_value=self.payload["email"]
        ):
            with patch(
                "users.serializers.RegisterSerializer.create",
                side_effect=IntegrityError("Duplicate email")
            ):
                with self.captureOnCommitCallbacks(execute=True):
                    response = self.client.post(
                        "/api/auth/register/",
                        self.payload,
                        format="json"
                    )

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)
        self.assertEqual(User.objects.count(), 1)
        publish.assert_not_called()

    @patch("users.kafka_producer.publish_event")
    def test_unrelated_integrity_error_is_not_hidden(self, publish):
        from django.db import IntegrityError

        with patch(
            "users.serializers.RegisterSerializer.create",
            side_effect=IntegrityError("Unexpected constraint")
        ):
            with self.captureOnCommitCallbacks(execute=True):
                with self.assertRaises(IntegrityError):
                    self.client.post(
                        "/api/auth/register/",
                        self.payload,
                        format="json"
                    )

        self.assertEqual(User.objects.count(), 0)
        publish.assert_not_called()
