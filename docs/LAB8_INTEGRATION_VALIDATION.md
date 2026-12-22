# LAB8 - Integration Validation Report

## 1. Scope

This report records the integration tests performed
for Auth, Shipping and Catalog interoperability.

It complements LAB8_VALIDATION.md without replacing it.

## 2. Test environment

- Windows and Docker Desktop
- Docker Compose
- Python 3.12
- Django
- PostgreSQL 17
- Apache Kafka 4.4.0
- RabbitMQ 4.4-management
- Catalog Spring Boot 4.1.2
- Java 17

Compose configuration: compose.lab8.yaml

Gateway URL: http://127.0.0.1:18091

## 3. Automated tests

| Microservice | SQLite | PostgreSQL |
|---|---|---|
| Auth | 12/12 | 12/12 |
| Shipping | 12/12 | 12/12 |
| Total | 24/24 | 24/24 |

Total distinct tests: 24.

Total successful executions across both databases: 48.

Kafka publication is mocked in the automated tests.
Real broker integration was tested separately.

## 4. Concurrent Auth registration

Two simultaneous registration requests were executed
against the same PostgreSQL database.

Results:

- One request returned HTTP 201.
- One request returned HTTP 400.
- Exactly one user was stored.

The database uniqueness constraint prevents duplicate
accounts under concurrent registration.

This test was performed with Kafka disabled.

## 5. Docker Compose validation

The LAB8 Compose configuration contains 11 services
and 3 persistent volumes.

Validated components:

- Auth
- Shipping
- Gateway
- PostgreSQL
- Kafka
- RabbitMQ
- Shipping consumer
- Service registration
- Auth migration
- Shipping migration
- Kafka initialization

All initialization containers completed with exit code 0.

All configured infrastructure health checks passed.

## 6. Auth integration

| Test | Result |
|---|---|
| Registration through Gateway | PASS |
| Login through Gateway | PASS |
| Authenticated profile | PASS |
| PostgreSQL user persistence | PASS |
| UserCreated publication | PASS |
| Sensitive data excluded from event | PASS |
| No additional event after login or profile | PASS |

The Auth Kafka topic contained one registration event.

The event identifier and aggregate identifier were
successfully inspected.

## 7. Shipping REST integration

| Test | Result |
|---|---|
| Shipment creation | PASS |
| Initial PREPARING status | PASS |
| Lookup by order identifier | PASS |
| PostgreSQL persistence | PASS |
| ShipmentCreated publication | PASS |
| Duplicate creation rejected with HTTP 409 | PASS |
| No duplicate Kafka event | PASS |

## 8. Shipping Saga compensation

| Test | Result |
|---|---|
| PREPARING to CANCELLED | PASS |
| ShipmentUpdated publication | PASS |
| Ten repeated cancellation requests | PASS |
| Stable updatedAt on repeated cancellation | PASS |
| No duplicate compensation event | PASS |
| CANCELLED to SHIPPED rejected with HTTP 409 | PASS |

Previous Kubernetes tests also validated concurrent
cancellation and competing status transitions.

The complete distributed Saga has not been implemented.

## 9. RabbitMQ integration

The PaymentCompleted event was published through the
actual RabbitMQ broker using a simulated Payment publisher.

| Test | Result |
|---|---|
| RabbitMQ message publication | PASS |
| Shipping consumer reception | PASS |
| Shipment creation in PostgreSQL | PASS |
| Shipment lookup through Gateway | PASS |
| ShipmentCreated publication to Kafka | PASS |
| Five duplicate payment messages | PASS |
| Exactly one shipment for the order | PASS |
| Invalid payment message routed to DLQ | PASS |
| No event for rejected payment | PASS |

Final queue state:

- Main queue: zero ready messages.
- Main queue: zero unacknowledged messages.
- Main queue: one consumer.
- Dead-letter queue: one invalid test message.

The invalid test message was intentionally retained.

The real Payment microservice was not used.

## 10. Persistence after restart

The LAB8 Compose environment was stopped and restarted
without removing persistent volumes.

Verified after restart:

- One Auth test user remained available.
- Two Shipping test records remained available.
- Auth Kafka offset remained 1.
- Shipping Kafka offset remained 3.
- Shipping events remained readable.
- RabbitMQ dead-letter message remained available.
- Gateway health returned healthy.
- Auth and Shipping service registration was restored.

All persistence checks passed.

## 11. Catalog JWT interoperability

Catalog image:

hamroudi/catalog-service:1.0.0

Catalog was deployed in a temporary isolated container
connected to the LAB8 Docker network.

The Auth signing key was converted to standard Base64
without exposing the secret.

Decoded signing key length: 50 bytes.

| Scenario | Expected | Actual | Result |
|---|---|---|---|
| Public GET | 200 | 200 | PASS |
| POST without JWT | 401 | 401 | PASS |
| POST with invalid JWT | 401 | 401 | PASS |
| POST with CUSTOMER JWT | 403 | 403 | PASS |
| POST with ADMIN JWT | 201 | 201 | PASS |
| PUT with ADMIN JWT | 200 | 200 | PASS |
| DELETE with ADMIN JWT | 204 | 204 | PASS |
| Final empty product list | Empty | Empty | PASS |

JWT interoperability was validated using actual tokens
issued by Auth.

Catalog was accessed directly rather than through
the LAB8 Gateway.

## 12. Catalog Kafka anomaly

A dedicated temporary topic was used:

lab8-catalog-jwt-test-events

First CRUD cycle:

- ProductCreated: FAILED
- ProductUpdated: PASS
- ProductDeleted: PASS

Observed error:

TimeoutException: Topic not present in metadata after 1000 ms.

Producer configuration:

max.block.ms=1000

The producer initialized during the first publication.
The initial metadata retrieval exceeded the configured
blocking timeout.

The database creation succeeded, but the corresponding
ProductCreated event was not delivered.

## 13. Catalog Kafka retest

A second CRUD cycle was performed without restarting
the Catalog producer.

| Event | Kafka offset | Result |
|---|---|---|
| ProductCreated | 2 | PASS |
| ProductUpdated | 3 | PASS |
| ProductDeleted | 4 | PASS |

Final producer statistics:

- Accepted: 6
- Succeeded: 5
- Failed: 1
- Rejected: 0

The second cycle passed all three event checks.

The first-publication defect remains unresolved.

Recommended actions for the Catalog owner:

- Review the producer metadata timeout.
- Consider increasing max.block.ms.
- Initialize the producer before accepting writes.
- Consider a transactional outbox for reliable recovery.
- Repeat cold-start integration tests.

No Catalog source files were modified.

## 14. Temporary resource cleanup

The following temporary resources were removed:

- Catalog test container.
- Dedicated ADMIN test account.
- Dedicated Catalog Kafka test topic.
- Temporary JWT and secret shell variables.
- Temporary PostgreSQL test container and network.

The main LAB8 environment and persistent volumes
were preserved.

Removing shell variables does not revoke previously
issued JWT tokens.

## 15. Security and configuration checks

Validated:

- .env is ignored by Git.
- .env is not tracked.
- .env.example contains placeholders.
- Dockerignore excludes local secrets and SQLite files.
- Django DEBUG defaults to False.
- Auth JWT includes the actual database role.
- Public registration creates CUSTOMER accounts.
- Concurrent duplicate registration is handled.

Remaining limitations:

- Shipping authorization requires hardening.
- JWT server-side revocation is not implemented.
- Kafka uses plaintext communication.
- PostgreSQL databases share one database account.
- Django development servers are used.

## 16. Integration acceptance status

| Component | Status |
|---|---|
| Auth REST integration | Validated |
| Shipping REST integration | Validated |
| PostgreSQL persistence | Validated |
| Auth Kafka producer | Validated |
| Shipping Kafka producer | Validated |
| Local Saga compensation | Validated |
| RabbitMQ transport | Validated |
| Auth-Catalog JWT interoperability | Validated |
| Catalog Kafka cold-start reliability | Defect detected |
| Complete distributed Saga | Pending |
| CQRS read model and dashboard | Pending |
| Full e-commerce integration | Pending |

## 17. Remaining technical limitations

The Compose databases are independent from the previously
migrated Kubernetes databases.

The latest Auth changes have not yet been deployed
to Kubernetes.

Kafka publication is best effort after database commit.

Event delivery is not guaranteed after a publication failure.

Historical database records are not automatically backfilled.

The infrastructure does not provide high availability.

## 18. Conclusion

Auth and Shipping integration tests passed within the
defined individual scope.

JWT compatibility with Catalog was successfully validated.

A Catalog Kafka cold-start publication defect was identified
and documented for the responsible service owner.

The environment is ready for further collective integration.

The complete LAB8 distributed Saga and CQRS implementation
still require contributions from the remaining team members.