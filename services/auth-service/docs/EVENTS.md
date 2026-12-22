# Auth Service - Kafka Events

## Configuration

- Topic: auth-events
- Bootstrap server: kafka:9092
- Schema version: 1
- Partition key: aggregateId
- Source: auth-service
- Aggregate type: User

Environment variables:

- KAFKA_BOOTSTRAP_SERVERS
- KAFKA_AUTH_TOPIC

## UserCreated

Published after a successful registration transaction.

Example:

```json
{
  "schemaVersion": 1,
  "eventId": "example-event-uuid",
  "eventType": "UserCreated",
  "occurredAt": "2026-12-22T18:51:59Z",
  "source": "auth-service",
  "aggregateType": "User",
  "aggregateId": "example-user-uuid",
  "data": {
    "before": null,
    "after": {
      "id": "example-user-uuid",
      "role": "CUSTOMER",
      "createdAt": "2026-12-22T18:51:59Z"
    }
  }
}
```

## Publication rules

Publication uses transaction.on_commit.

No event is published for failed registration,
duplicate registration, login, logout or profile reads.

Passwords, password hashes, JWTs, email addresses
and names are excluded from event payloads.

## Delivery guarantees

Producer idempotence is enabled.
Acknowledgements: all.

Publication is best effort after database commit.

A failure between commit and Kafka delivery can
cause event loss.

Consumer deduplication by eventId is recommended.

No Transactional Outbox or historical backfill
is currently implemented.
