import json
import logging
import uuid

from datetime import datetime, timezone

from confluent_kafka import Producer
from django.conf import settings
from django.db import transaction


logger = logging.getLogger(__name__)


def publish_event(event):
    if not settings.KAFKA_BOOTSTRAP_SERVERS:
        logger.warning("Kafka is not configured")
        return

    delivery_errors = []

    def delivery_report(error, message):
        if error is not None:
            delivery_errors.append(str(error))
        else:
            logger.info(
                "Kafka event delivered: %s topic=%s partition=%s offset=%s",
                event["eventId"],
                message.topic(),
                message.partition(),
                message.offset(),
            )

    try:
        producer = Producer({
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
            "client.id": "auth-service",
            "enable.idempotence": True,
            "acks": "all",
            "max.in.flight.requests.per.connection": 5,
            "message.timeout.ms": 5000,
            "request.timeout.ms": 3000,
            "allow.auto.create.topics": False,
        })

        producer.produce(
            topic=settings.KAFKA_AUTH_TOPIC,
            key=event["aggregateId"].encode("utf-8"),
            value=json.dumps(event).encode("utf-8"),
            callback=delivery_report,
        )

        remaining = producer.flush(6)

        if remaining or delivery_errors:
            logger.error(
                "Kafka delivery failed: event=%s remaining=%s errors=%s",
                event["eventId"],
                remaining,
                delivery_errors,
            )

    except Exception:
        logger.exception(
            "Kafka publication failed: event=%s",
            event["eventId"],
        )


def publish_user_created(user):
    event = {
        "schemaVersion": 1,
        "eventId": str(uuid.uuid4()),
        "eventType": "UserCreated",
        "occurredAt": datetime.now(timezone.utc).isoformat(),
        "source": "auth-service",
        "aggregateType": "User",
        "aggregateId": str(user.id),
        "data": {
            "before": None,
            "after": {
                "id": str(user.id),
                "role": user.role,
                "createdAt": user.created_at,
            },
        },
    }

    transaction.on_commit(
        lambda: publish_event(event)
    )
