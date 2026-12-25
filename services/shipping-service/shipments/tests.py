import json

from unittest.mock import patch

from django.db import transaction
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Shipment
from .kafka_producer import publish_shipment_created
from .management.commands.consume_payments import create_shipment


class ShippingKafkaTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        from datetime import datetime, timedelta, timezone
        import jwt

        self.jwt_secret = "lab9-test-only-secret-key-32-bytes-minimum"

        self.settings_override = self.settings(
            JWT_SECRET_KEY=self.jwt_secret
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        now = datetime.now(timezone.utc)

        token = jwt.encode(
            {
                "sub": "lab9-test-admin",
                "role": "ADMIN",
                "iat": now,
                "exp": now + timedelta(hours=1),
            },
            self.jwt_secret,
            algorithm="HS256",
        )

        self.client.credentials(
            HTTP_AUTHORIZATION="Bearer " + token
        )
        self.url = "/api/shipments"

        self.payload = {
            "orderId": "LAB8-AUTOMATED-001",
            "address": {
                "name": "Test Client",
                "address": "123 Test Street",
                "city": "Casablanca"
            }
        }

    def create_delivery(self):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(
                self.url,
                self.payload,
                format="json"
            )

    def update_status(self, shipment_id, new_status):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.patch(
                f"{self.url}/{shipment_id}/status",
                {"status": new_status},
                format="json"
            )

    def payment_event(self):
        return json.dumps({
            "event_type": "PaymentCompleted",
            "status": "SUCCESS",
            "order_id": "LAB8-RABBIT-TEST-001",
            "address": self.payload["address"]
        }).encode("utf-8")

    @patch("shipments.kafka_producer.publish_event")
    def test_creation_publishes_event(self, publish):
        response = self.create_delivery()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Shipment.objects.count(), 1)

        publish.assert_called_once()

        event = publish.call_args.args[0]

        self.assertEqual(event["schemaVersion"], 1)
        self.assertEqual(event["eventType"], "ShipmentCreated")
        self.assertEqual(event["source"], "shipping-service")
        self.assertEqual(event["aggregateType"], "Shipment")
        self.assertEqual(
            event["aggregateId"],
            str(response.data["id"])
        )
        self.assertIsNone(event["data"]["before"])
        self.assertEqual(
            event["data"]["after"]["status"],
            "PREPARING"
        )

    @patch("shipments.kafka_producer.publish_event")
    def test_duplicate_creation_does_not_publish(self, publish):
        self.assertEqual(self.create_delivery().status_code, 201)
        publish.reset_mock()

        response = self.create_delivery()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(Shipment.objects.count(), 1)
        publish.assert_not_called()

    @patch("shipments.kafka_producer.publish_event")
    def test_status_update_publishes_event(self, publish):
        shipment_id = self.create_delivery().data["id"]
        publish.reset_mock()

        response = self.update_status(shipment_id, "SHIPPED")

        self.assertEqual(response.status_code, 200)
        publish.assert_called_once()

        event = publish.call_args.args[0]

        self.assertEqual(event["eventType"], "ShipmentUpdated")
        self.assertEqual(
            event["data"]["before"]["status"],
            "PREPARING"
        )
        self.assertEqual(
            event["data"]["after"]["status"],
            "SHIPPED"
        )

        shipment = Shipment.objects.get(id=shipment_id)
        self.assertEqual(shipment.status, "SHIPPED")

    @patch("shipments.kafka_producer.publish_event")
    def test_compensation_publishes_event(self, publish):
        shipment_id = self.create_delivery().data["id"]
        publish.reset_mock()

        response = self.update_status(shipment_id, "CANCELLED")

        self.assertEqual(response.status_code, 200)
        publish.assert_called_once()

        event = publish.call_args.args[0]

        self.assertEqual(event["eventType"], "ShipmentUpdated")
        self.assertEqual(
            event["data"]["before"]["status"],
            "PREPARING"
        )
        self.assertEqual(
            event["data"]["after"]["status"],
            "CANCELLED"
        )

    @patch("shipments.kafka_producer.publish_event")
    def test_repeated_compensation_is_idempotent(self, publish):
        shipment_id = self.create_delivery().data["id"]

        first = self.update_status(shipment_id, "CANCELLED")
        self.assertEqual(first.status_code, 200)

        updated_at = first.data["updatedAt"]

        publish.reset_mock()

        for _ in range(10):
            response = self.update_status(
                shipment_id,
                "CANCELLED"
            )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["status"], "CANCELLED")
            self.assertEqual(
                response.data["updatedAt"],
                updated_at
            )

        shipment = Shipment.objects.get(id=shipment_id)

        self.assertEqual(shipment.updated_at, updated_at)
        publish.assert_not_called()

    @patch("shipments.kafka_producer.publish_event")
    def test_invalid_transition_does_not_publish(self, publish):
        shipment_id = self.create_delivery().data["id"]
        self.update_status(shipment_id, "CANCELLED")

        publish.reset_mock()

        response = self.update_status(shipment_id, "SHIPPED")

        self.assertEqual(response.status_code, 409)

        shipment = Shipment.objects.get(id=shipment_id)

        self.assertEqual(shipment.status, "CANCELLED")
        publish.assert_not_called()

    @patch("shipments.kafka_producer.publish_event")
    def test_get_does_not_publish(self, publish):
        self.create_delivery()
        publish.reset_mock()

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.get(self.url)

            by_order = self.client.get(
                f"{self.url}/order/{self.payload['orderId']}"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(by_order.status_code, 200)
        publish.assert_not_called()

    @patch("shipments.kafka_producer.publish_event")
    def test_invalid_creation_does_not_publish(self, publish):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                self.url,
                {},
                format="json"
            )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Shipment.objects.count(), 0)
        publish.assert_not_called()

    @patch("shipments.kafka_producer.publish_event")
    def test_payment_completed_publishes_event(self, publish):
        with self.captureOnCommitCallbacks(execute=True):
            shipment, created = create_shipment(
                self.payment_event()
            )

        self.assertTrue(created)
        self.assertEqual(shipment.status, "PREPARING")
        self.assertEqual(Shipment.objects.count(), 1)

        publish.assert_called_once()

        event = publish.call_args.args[0]

        self.assertEqual(event["eventType"], "ShipmentCreated")
        self.assertEqual(
            event["aggregateId"],
            str(shipment.id)
        )

    @patch("shipments.kafka_producer.publish_event")
    def test_repeated_payment_does_not_publish(self, publish):
        with self.captureOnCommitCallbacks(execute=True):
            first, created = create_shipment(
                self.payment_event()
            )

        self.assertTrue(created)
        publish.reset_mock()

        for _ in range(5):
            with self.captureOnCommitCallbacks(execute=True):
                shipment, created = create_shipment(
                    self.payment_event()
                )

            self.assertFalse(created)
            self.assertEqual(shipment.id, first.id)

        self.assertEqual(Shipment.objects.count(), 1)
        publish.assert_not_called()

    @patch("shipments.kafka_producer.publish_event")
    def test_event_excludes_personal_address(self, publish):
        self.create_delivery()

        publish.assert_called_once()

        event = publish.call_args.args[0]
        snapshot = event["data"]["after"]

        self.assertEqual(
            set(snapshot.keys()),
            {
                "id",
                "orderId",
                "status",
                "createdAt",
                "updatedAt"
            }
        )

    @patch("shipments.kafka_producer.publish_event")
    def test_rollback_does_not_publish(self, publish):
        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(RuntimeError):
                with transaction.atomic():

                    shipment = Shipment.objects.create(
                        order_id="LAB8-ROLLBACK-001",
                        recipient_name="Test Client",
                        address="123 Test Street",
                        city="Casablanca",
                        tracking_number="MSOA-ROLLBACK001",
                        status="PREPARING"
                    )

                    publish_shipment_created(shipment)

                    publish.assert_not_called()

                    raise RuntimeError("Simulated rollback")

        self.assertFalse(
            Shipment.objects.filter(
                order_id="LAB8-ROLLBACK-001"
            ).exists()
        )

        publish.assert_not_called()
