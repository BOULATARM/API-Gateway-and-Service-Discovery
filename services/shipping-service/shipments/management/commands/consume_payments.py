
import json
import os
import time
import uuid

import pika
from django.core.management.base import BaseCommand
from django.db import transaction
from shipments.models import Shipment


# RabbitMQ configuration
QUEUE = "shipping.payment_completed"
DEAD_LETTER_QUEUE = "shipping.payment_completed.dlq"


def create_shipment(body):
    """
    Validate a PaymentCompleted event and create a shipment.
    Duplicate order IDs do not create duplicate shipments.
    """

    event = json.loads(body)

    if not isinstance(event, dict):
        raise ValueError("Le message doit etre un objet JSON")

    event_type = event.get("event_type")

    if event_type != "PaymentCompleted":
        raise ValueError(
            f"Evenement non supporte : {event_type}"
        )

    status = event.get("status")

    if status != "SUCCESS":
        raise ValueError(
            f"Paiement non confirme : status={status}"
        )

    order_id = event.get("order_id")

    if not isinstance(order_id, str) or not order_id.strip():
        raise ValueError("order_id manquant ou invalide")

    address = event.get("address")

    if not isinstance(address, dict):
        raise ValueError(
            "Adresse manquante ou format incorrect"
        )

    required_fields = ["name", "address", "city"]

    for field in required_fields:
        value = address.get(field)

        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Champ adresse manquant : {field}"
            )

    # Create shipment in SQLite
    with transaction.atomic():

        shipment, created = Shipment.objects.get_or_create(
            order_id=order_id,
            defaults={
                "id": str(uuid.uuid4()),
                "recipient_name": address["name"],
                "address": address["address"],
                "city": address["city"],
                "tracking_number": (
                    "MSOA-" + uuid.uuid4().hex[:12].upper()
                ),
                "status": "PREPARING",
            },
        )

    return shipment, created


class Command(BaseCommand):

    help = "Consume PaymentCompleted events from RabbitMQ"

    def handle(self, *args, **options):

        credentials = pika.PlainCredentials(
            os.getenv("RABBITMQ_USER", "admin"),
            os.getenv("RABBITMQ_PASSWORD", "admin123"),
        )

        params = pika.ConnectionParameters(
            host=os.getenv("RABBITMQ_HOST", "localhost"),
            port=int(os.getenv("RABBITMQ_PORT", "5672")),
            credentials=credentials,
            heartbeat=60,
            blocked_connection_timeout=30,
        )

        self.stdout.write(
            "Demarrage du Consumer RabbitMQ Shipping..."
        )

        while True:

            connection = None

            try:
                # Connect to RabbitMQ
                connection = pika.BlockingConnection(params)
                channel = connection.channel()

                # Main quorum queue
                channel.queue_declare(
                    queue=QUEUE,
                    durable=True,
                    arguments={
                        "x-queue-type": "quorum"
                    },
                )

                # Queue for invalid events
                channel.queue_declare(
                    queue=DEAD_LETTER_QUEUE,
                    durable=True,
                    arguments={
                        "x-queue-type": "quorum"
                    },
                )

                # One unacknowledged message at a time
                channel.basic_qos(prefetch_count=1)

                # Require broker confirmation when sending
                # invalid messages to the DLQ.
                channel.confirm_delivery()

                def callback(ch, method, properties, body):

                    try:
                        event = json.loads(body)

                        self.stdout.write(
                            f"Evenement recu : {event.get('event_type')}"
                            if isinstance(event, dict)
                            else "Evenement recu : format invalide"
                        )

                        shipment, created = create_shipment(body)

                    except (
                        ValueError,
                        KeyError,
                        TypeError,
                        UnicodeDecodeError,
                    ) as exc:

                        self.stderr.write(
                            self.style.WARNING(
                                f"Message invalide : {exc}"
                            )
                        )

                        # Send invalid event to a separate queue
                        # instead of repeatedly processing it.
                        ch.basic_publish(
                            exchange="",
                            routing_key=DEAD_LETTER_QUEUE,
                            body=body,
                            properties=pika.BasicProperties(
                                content_type="application/json",
                                delivery_mode=2,
                                headers={
                                    "error_reason": str(exc)[:500],
                                    "original_queue": QUEUE,
                                },
                            ),
                            mandatory=True,
                        )

                        # ACK only after broker confirms DLQ publish.
                        ch.basic_ack(
                            delivery_tag=method.delivery_tag
                        )

                        self.stdout.write(
                            "Message invalide conserve dans la DLQ"
                        )

                        return

                    except Exception as exc:
                        self.stderr.write(
                            self.style.ERROR(
                                f"Erreur technique : {exc}"
                            )
                        )

                        # No ACK. A connection closure allows
                        # the broker to redeliver the message.
                        raise

                    if created:
                        self.stdout.write(
                            self.style.SUCCESS(
                                f"Livraison creee : {shipment.id}"
                            )
                        )
                    else:
                        self.stdout.write(
                            self.style.WARNING(
                                f"Livraison deja existante : "
                                f"{shipment.order_id}"
                            )
                        )

                    # Confirm after successful database processing
                    ch.basic_ack(
                        delivery_tag=method.delivery_tag
                    )

                # Register consumer
                channel.basic_consume(
                    queue=QUEUE,
                    on_message_callback=callback,
                    auto_ack=False,
                )

                self.stdout.write(
                    self.style.SUCCESS(
                        "Consumer Shipping connecte a RabbitMQ !"
                    )
                )

                self.stdout.write(
                    f"En attente de messages sur : {QUEUE}"
                )

                channel.start_consuming()

            except KeyboardInterrupt:

                self.stdout.write(
                    self.style.WARNING(
                        "Arret du Consumer Shipping"
                    )
                )
                break

            except Exception as exc:

                self.stderr.write(
                    self.style.ERROR(
                        f"Connexion/traitement : {exc}"
                    )
                )

                try:
                    time.sleep(3)
                except KeyboardInterrupt:
                    break

            finally:

                if connection and connection.is_open:
                    connection.close()
