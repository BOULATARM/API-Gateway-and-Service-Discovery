# Shipping Service - Kafka Events

## Configuration

- Topic: shipping-events
- Bootstrap server: kafka:9092
- Schema version: 1
- Partition key: aggregateId
- Source: shipping-service
- Aggregate type: Shipment

Environment variables:

- KAFKA_BOOTSTRAP_SERVERS
- KAFKA_SHIPPING_TOPIC

## ShipmentCreated

Published after successful REST creation or creation
by the PaymentCompleted handler.

The before snapshot is null.
The after snapshot contains the created shipment.

## ShipmentUpdated

Published after a successful status transition.

Example:

```json
{
  "schemaVersion": 1,
  "eventId": "example-event-uuid",
  "eventType": "ShipmentUpdated",
  "occurredAt": "2026-12-22T19:06:19Z",
  "source": "shipping-service",
  "aggregateType": "Shipment",
  "aggregateId": "example-shipment-uuid",
  "data": {
    "before": {
      "id": "example-shipment-uuid",
      "orderId": "ORDER-001",
      "status": "PREPARING",
      "createdAt": "2026-12-22T19:05:26Z",
      "updatedAt": "2026-12-22T19:05:26Z"
    },
    "after": {
      "id": "example-shipment-uuid",
      "orderId": "ORDER-001",
      "status": "CANCELLED",
      "createdAt": "2026-12-22T19:05:26Z",
      "updatedAt": "2026-12-22T19:06:19Z"
    }
  }
}
```

## Allowed transitions

| Current status | Allowed next status |
|---|---|
| PREPARING | SHIPPED, CANCELLED |
| SHIPPED | IN_TRANSIT |
| IN_TRANSIT | DELIVERED |
| DELIVERED | None |
| CANCELLED | None |

A repeated CANCELLED request returns HTTP 200
without modifying the shipment or publishing an event.

## Publication rules

- Publish after successful database commit.
- No event for GET requests.
- No event for invalid transitions.
- No event for duplicate creation.
- No event for repeated PaymentCompleted processing.
- No event for transaction rollback.

Recipient names and delivery addresses are excluded
from event payloads.

## Delivery guarantees

Producer idempotence is enabled.
Acknowledgements: all.

Publication remains best effort after commit.

Consumers should deduplicate events using eventId.

Transactional Outbox and historical backfill are
not currently implemented.
