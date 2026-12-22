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
