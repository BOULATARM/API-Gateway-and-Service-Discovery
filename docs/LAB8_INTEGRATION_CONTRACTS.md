# LAB8 - Integration Contracts

## 1. Purpose

This document defines the implemented Auth and Shipping
interfaces and the proposed contracts for collective
Saga and CQRS integration.

Implemented interfaces and proposed interfaces must
not be confused.

## 2. Internal service addresses

| Service | Address | Status |
|---|---|---|
| Auth | http://auth-service:8081 | Validated |
| Shipping | http://shipping-service:9192 | Validated |
| Gateway | http://gateway:8080 | Validated |
| Catalog | http://catalog-service:8082 | Integration pending |
| Orders | http://orders-service:8084 | Integration pending |

Inventory and Payment addresses must be confirmed
by their respective owners.

## 3. Auth REST contract

### Registration

POST /api/auth/register/

Request:

{
  "name": "Example User",
  "email": "user@example.com",
  "password": "example-password"
}

Responses:

- 201: User created.
- 400: Invalid data or duplicate email.

Public registration always creates a CUSTOMER account.

Concurrent duplicate registration is handled using
the database uniqueness constraint.

### Login

POST /api/auth/login/

Request:

{
  "email": "user@example.com",
  "password": "example-password"
}

Successful response includes:

- access_token
- token
- token_type
- expires_in
- user

### Profile

GET /api/auth/me/

Authorization: Bearer JWT

Responses:

- 200: Authenticated user.
- 401: Missing or invalid authentication.

### Logout

POST /api/auth/logout/

Logout does not implement server-side JWT revocation.

## 4. JWT interoperability

Algorithm: HS256

Token lifetime: 3600 seconds.

Claims:

- sub: User identifier.
- role: Actual database user role.
- iat: Issued-at timestamp.
- exp: Expiration timestamp.

Roles used in integration tests:

- CUSTOMER
- ADMIN

Catalog requires MSOA_JWT_SECRET to contain the standard
Base64 encoding of the raw Auth signing key.

The decoded key must contain at least 32 bytes.

The Catalog role claim is configured as role.

The tested Auth key contained 50 bytes.

Never expose signing keys or complete JWT tokens in logs,
documentation or Git commits.

## 5. Catalog authorization contract

| Operation | Authentication | Expected HTTP |
|---|---|---|
| GET /products | Public | 200 |
| POST /products | Missing token | 401 |
| POST /products | Invalid token | 401 |
| POST /products | CUSTOMER | 403 |
| POST /products | ADMIN | 201 |
| PUT /products/{id} | ADMIN | 200 |
| DELETE /products/{id} | ADMIN | 204 |

All these scenarios were successfully tested using the
published Catalog Docker image and real Auth tokens.

Catalog was tested directly through an isolated container.
Its registration in the LAB8 Gateway remains pending.

## 6. Shipping REST contract

### Create shipment

POST /api/shipments

Request:

{
  "orderId": "ORDER-001",
  "address": {
    "name": "Example Customer",
    "address": "Example Address",
    "city": "Casablanca"
  }
}

Responses:

- 201: Shipment created.
- 400: Invalid request.
- 409: Shipment already exists for the order.

The initial shipment status is PREPARING.

Each order can have only one shipment.

### List shipments

GET /api/shipments

Response: HTTP 200.

### Find shipment by order

GET /api/shipments/order/{orderId}

Responses:

- 200: Shipment found.
- 404: Shipment not found.

### Update shipment status

PATCH /api/shipments/{shipmentId}/status

Request:

{
  "status": "CANCELLED"
}

Responses:

- 200: Successful update.
- 400: Invalid status or request.
- 404: Shipment not found.
- 409: Invalid status transition.

## 7. Shipping state machine

Allowed transitions:

PREPARING -> SHIPPED
PREPARING -> CANCELLED
SHIPPED -> IN_TRANSIT
IN_TRANSIT -> DELIVERED

DELIVERED and CANCELLED are terminal states.

Repeated CANCELLED requests return HTTP 200 without
changing updatedAt or publishing duplicate events.

Status updates use a PostgreSQL row lock inside an
atomic database transaction.

## 8. Shipping Saga compensation

The implemented compensation operation is:

PATCH /api/shipments/{shipmentId}/status

{
  "status": "CANCELLED"
}

The Order orchestrator should first retrieve the shipment:

GET /api/shipments/order/{orderId}

If the shipment is PREPARING, request cancellation.

If the shipment is already CANCELLED, compensation is
considered successfully completed.

If the shipment has already been dispatched, automatic
cancellation is rejected.

A separate business recovery process is then required.

If no shipment exists, the orchestrator must consider
the possibility of a delayed PaymentCompleted message.

Handling late payment events after order cancellation
requires an additional collective coordination mechanism.

This mechanism is not implemented yet.

## 9. RabbitMQ payment contract

Queue:

shipping.payment_completed

Dead-letter queue:

shipping.payment_completed.dlq

Expected message:

{
  "event_type": "PaymentCompleted",
  "status": "SUCCESS",
  "order_id": "ORDER-001",
  "address": {
    "name": "Example Customer",
    "address": "Example Address",
    "city": "Casablanca"
  }
}

Processing rules:

- Validate event type and payment status.
- Validate order identifier and delivery address.
- Create a shipment inside a local transaction.
- Prevent duplicate shipments using order_id uniqueness.
- Acknowledge successful processing.
- Route invalid messages to the dead-letter queue.
- Allow redelivery after technical processing failures.

The actual RabbitMQ transport was tested using a
simulated Payment service publisher.

Integration with the real Payment service remains pending.

## 10. Common Kafka event envelope

{
  "schemaVersion": 1,
  "eventId": "unique-event-uuid",
  "eventType": "EventType",
  "occurredAt": "UTC-ISO-8601-timestamp",
  "source": "service-name",
  "aggregateType": "AggregateType",
  "aggregateId": "aggregate-identifier",
  "data": {
    "before": null,
    "after": {}
  }
}

Kafka message key: aggregateId.

Creation:

- before: null
- after: Created snapshot

Update:

- before: Previous snapshot
- after: Updated snapshot

Deletion:

- before: Previous snapshot
- after: null

Publish events only after successful database commits.

## 11. Auth Kafka contract

Topic: auth-events

Source: auth-service

Aggregate type: User

Implemented event: UserCreated

Snapshot:

{
  "id": "user-uuid",
  "role": "CUSTOMER",
  "createdAt": "UTC-ISO-8601-timestamp"
}

No password, password hash, email, name or JWT is included.

Login, profile access and rejected registrations
do not publish UserCreated events.

## 12. Shipping Kafka contract

Topic: shipping-events

Source: shipping-service

Aggregate type: Shipment

Implemented events:

- ShipmentCreated
- ShipmentUpdated

Snapshot:

{
  "id": "shipment-uuid",
  "orderId": "ORDER-001",
  "status": "PREPARING",
  "createdAt": "UTC-ISO-8601-timestamp",
  "updatedAt": "UTC-ISO-8601-timestamp"
}

Delivery addresses and customer names are excluded.

Shipment creation through REST or RabbitMQ publishes
ShipmentCreated after the successful commit.

Status changes publish ShipmentUpdated.

Repeated compensation, duplicate creation, rejected
transitions and GET requests do not publish new events.

## 13. Catalog Kafka contract

Topic: catalog-events

Source: catalog-service

Aggregate type: Product

Events:

- ProductCreated
- ProductUpdated
- ProductDeleted

Snapshot fields:

- id
- name
- category
- price
- image
- description

The event envelope is compatible with Auth and Shipping.

A first-publication timeout was detected during the
integration test.

The producer used max.block.ms=1000.

The initial ProductCreated event failed while Kafka
metadata was being retrieved.

A subsequent test successfully published all three events.

The cold-start issue remains unresolved.

## 14. Proposed collective Saga

Recommended coordinator: Order service.

This is a proposed orchestration contract, not an
implemented distributed Saga.

Forward operations:

1. Validate customer and order information.
2. Reserve inventory.
3. Persist the order.
4. Process payment.
5. Confirm payment and update order status.
6. Create the shipment through PaymentCompleted.

Possible compensations:

- Release reserved inventory.
- Cancel the order.
- Refund or reverse payment when applicable.
- Cancel the shipment if it is still PREPARING.

The coordinator must track completed steps and compensate
only operations that were successfully performed.

Compensations should normally follow reverse execution
order, subject to business constraints.

Inventory and Payment owners must confirm their actual
compensation endpoints and message contracts.

The group must implement retries, idempotency, failure
recovery and delayed-event handling.

## 15. Proposed CQRS integration

The dashboard service should consume events from:

- auth-events
- shipping-events
- catalog-events
- Additional Order, Inventory and Payment topics
  after agreement with their owners.

The consumer should:

1. Validate schemaVersion.
2. Identify the source and event type.
3. Deduplicate using eventId.
4. Update the local read model.
5. Persist the projection and processed event atomically.
6. Commit Kafka offsets after successful persistence.

The read model must use its own database.

Proposed REST endpoint:

GET /api/dashboard

Possible dashboard indicators:

- Total registered users.
- Users grouped by role.
- Shipments grouped by status.
- Total products.
- Order and payment indicators after integration.

The dashboard must read its own projections instead
of querying every microservice database.

The dashboard, consumer and read model are not
implemented by the current Auth and Shipping changes.

## 16. Delivery guarantees and limitations

Kafka publication currently uses a best-effort
after-commit approach.

A successful database commit does not guarantee
successful event delivery.

A transactional outbox is recommended for reliable
event recovery.

Kafka producer idempotence does not guarantee
exactly-once business processing.

Consumers must handle duplicates and possible
out-of-order events.

Existing historical records require a separate
backfill or snapshot initialization strategy.

The CQRS read model is eventually consistent.

The current infrastructure uses single PostgreSQL
and Kafka instances and is not highly available.

## 17. Integration status

Implemented and validated:

- Auth REST and JWT interoperability.
- Shipping REST and local compensation.
- Auth and Shipping Kafka producers.
- RabbitMQ transport and duplicate handling.
- PostgreSQL persistence.
- Isolated LAB8 Docker Compose infrastructure.

Pending collective implementation:

- Complete distributed Saga.
- Inventory and Payment compensation contracts.
- Full service integration through the Gateway.
- CQRS consumer, read model and dashboard.
- Catalog cold-start publication correction.
- End-to-end collective failure scenarios.