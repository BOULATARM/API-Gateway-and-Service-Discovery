# LAB8 - Collective Integration Tasks

## 1. Objective

Complete the distributed Saga and CQRS architecture
required by LAB8 using the validated Auth and Shipping
integration environment.

This responsibility allocation is a proposal that
must be confirmed by the team.

## 2. Auth and Shipping

Owner: Mouad Boulatar.

Completed:

- PostgreSQL migration.
- Persistent database configuration.
- REST API integration.
- JWT role interoperability.
- Concurrent registration protection.
- Local Shipping Saga compensation.
- Idempotent cancellation.
- Auth and Shipping Kafka producers.
- RabbitMQ consumer integration.
- Automated and integration tests.
- Dedicated LAB8 Docker Compose configuration.
- Integration documentation.

Remaining:

- Update Kubernetes Auth images with the latest changes.
- Participate in collective integration tests.
- Coordinate handling of delayed payment events.
- Confirm authorization requirements for Shipping.

## 3. Catalog service

Remaining tasks:

- Correct the first Kafka publication timeout.
- Review max.block.ms=1000.
- Validate producer initialization.
- Repeat cold-start CRUD event tests.
- Integrate Catalog into LAB8 Docker Compose.
- Register Catalog with the Gateway.
- Configure JWT interoperability using the shared key.
- Validate database management requirements.

Acceptance criteria:

- Public product reads return HTTP 200.
- CUSTOMER product writes return HTTP 403.
- ADMIN product writes succeed.
- All CRUD events are published, including the first
  operation after startup.
- Catalog is accessible through the Gateway.

## 4. Order service

Proposed responsibility: Saga coordinator.

Remaining tasks:

- Integrate Order into LAB8 Docker Compose.
- Disable standalone mode for collective integration.
- Connect Catalog, Inventory, Payment and Shipping.
- Persist Saga execution state.
- Track successfully completed local transactions.
- Implement compensation coordination.
- Implement retries and recovery after failures.
- Publish agreed Order Kafka events.
- Register Order with the Gateway.

Shipping compensation contract:

GET /api/shipments/order/{orderId}

PATCH /api/shipments/{shipmentId}/status

Request:

{
  "status": "CANCELLED"
}

Repeated cancellation returns HTTP 200.

Cancellation of dispatched shipments is rejected.

The coordinator must handle delayed PaymentCompleted
messages after order cancellation.

## 5. Inventory service

Remaining tasks:

- Confirm actual REST or gRPC interfaces.
- Configure persistent database storage.
- Implement or validate stock reservation.
- Implement or validate stock release.
- Prevent negative stock.
- Make reservation and compensation idempotent.
- Publish agreed Inventory Kafka events.
- Integrate with the Order Saga.
- Register the service with the Gateway if required.

Acceptance criteria:

- Insufficient stock rejects the reservation.
- Failed orders release previously reserved stock.
- Repeated compensation does not increase stock twice.

## 6. Payment service

Remaining tasks:

- Configure persistent database storage.
- Confirm payment processing interfaces.
- Implement or validate payment compensation.
- Prevent duplicate charges and refunds.
- Publish successful PaymentCompleted messages.
- Publish agreed Payment Kafka events.
- Integrate with the Order Saga.

RabbitMQ destination queue:

shipping.payment_completed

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

Acceptance criteria:

- Successful payment creates exactly one shipment.
- Failed payment does not create a shipment.
- Repeated payment events do not create duplicates.
- Payment compensation follows the agreed business rules.

## 7. CQRS Dashboard

Owner: To be assigned by the team.

Remaining tasks:

- Create a dedicated dashboard microservice.
- Create an independent read-model database.
- Implement Kafka consumers.
- Subscribe to the agreed domain-event topics.
- Validate event schema versions.
- Deduplicate events using eventId.
- Handle missing and out-of-order events.
- Persist projections before committing Kafka offsets.
- Define historical data initialization.
- Expose an aggregated REST endpoint.

Proposed endpoint:

GET /api/dashboard

Initial topics:

- auth-events
- shipping-events
- catalog-events

Additional topics must be agreed with the corresponding
service owners.

Proposed indicators:

- Total registered users.
- Users grouped by role.
- Shipments grouped by status.
- Total products.
- Orders grouped by status.
- Payment indicators.
- Inventory indicators.

The dashboard must query its own read model rather than
directly accessing every service database.

## 8. Collective Saga acceptance tests

Scenario 1: Successful order.

Expected:

- Stock reserved.
- Order persisted.
- Payment successful.
- Shipment created.
- Final states consistent.

Scenario 2: Insufficient stock.

Expected:

- Order rejected or cancelled.
- No payment charged.
- No shipment created.

Scenario 3: Order persistence failure after reservation.

Expected:

- Reserved stock released.
- No payment charged.

Scenario 4: Payment failure.

Expected:

- Order cancelled.
- Reserved stock released.
- No shipment created.

Scenario 5: Failure after successful payment.

Expected:

- Applicable payment compensation executed.
- Order state reconciled.
- Stock compensation executed when appropriate.
- Existing PREPARING shipment cancelled when applicable.

Scenario 6: Duplicate messages.

Expected:

- No duplicate shipment.
- No duplicate payment.
- No duplicate stock compensation.

Scenario 7: Coordinator restart.

Expected:

- Saga state recovered.
- Pending operations resumed safely.

Scenario 8: Delayed payment after cancellation.

Expected:

- Cancelled orders do not result in unintended shipments.
- Payment and shipment states are reconciled.

## 9. CQRS acceptance tests

- UserCreated updates the user projection.
- ShipmentCreated updates shipment counts.
- ShipmentUpdated updates shipment status.
- ProductCreated updates the product projection.
- ProductUpdated updates product information.
- ProductDeleted removes the product projection.
- Duplicate events do not alter aggregates twice.
- Consumer restart preserves projection consistency.
- Dashboard reads from its dedicated database.
- Missing events are detected and reconciled.

## 10. Integration sequence

1. Confirm responsibilities and service contracts.
2. Correct Catalog Kafka cold-start behavior.
3. Integrate the remaining services into LAB8 Compose.
4. Confirm Inventory and Payment compensation contracts.
5. Implement the Order Saga coordinator.
6. Implement remaining Kafka producers.
7. Implement the CQRS consumer and read model.
8. Expose the dashboard REST endpoint.
9. Execute collective acceptance tests.
10. Finalize documentation and publish the group version.

## 11. Definition of done

LAB8 collective integration is complete when:

- All required microservices are connected.
- Database management requirements are satisfied.
- Distributed Saga scenarios are validated.
- Compensation operations are tested.
- Required domain events are published.
- CQRS projections are maintained.
- The dashboard REST endpoint returns aggregated data.
- Collective failure and restart scenarios are tested.
- Known limitations are documented.
- The final group version is committed and published.

## 12. Current status

Auth and Shipping individual integration is validated
within the tested scope.

The complete distributed Saga and CQRS architecture
remain collective implementation tasks.

No untested collective functionality is declared complete.