# LAB8 - Technical Validation

## Scope

Auth Service, Shipping Service, PostgreSQL,
Apache Kafka and NGINX on Minikube.

## Kubernetes

| Deployment | Ready |
|---|---|
| Auth | 3/3 |
| Shipping | 3/3 |
| PostgreSQL | 1/1 |
| Kafka | 1/1 |
| NGINX | 1/1 |

Active pods: 9/9.
Migration jobs: Completed.

## Database migration

- PostgreSQL version: 17.
- auth_db and shipping_db.
- Persistent volume: 2Gi.
- Shipping fixture imported successfully.
- PostgreSQL persistence verified after pod replacement.
- Eight shipments returned by the final REST check.

## Automated tests

| Service | SQLite | PostgreSQL | Final SQLite |
|---|---|---|---|
| Auth | 6/6 | 6/6 | 6/6 |
| Shipping | 12/12 | 12/12 | 12/12 |

Total: 18 distinct tests.
Successful executions: 54.
Failures: 0.

Kafka publication is mocked in automated tests.
Real Kafka delivery is verified separately.

## Compensation and concurrency

- Ten sequential cancellation requests: HTTP 200.
- Identical updatedAt for repeated cancellations.
- Thirty concurrent cancellation requests: HTTP 200.
- Competing SHIPPED and CANCELLED transitions:
  one accepted and one rejected with HTTP 409.
- Final database state verified.

These tests cover selected concurrency scenarios.

## Kafka integration

Topic auth-events:

- UserCreated: 1 event.

Topic shipping-events:

- ShipmentCreated: 2 events.
- ShipmentUpdated: 1 event.

Duplicate registration, duplicate shipment creation,
invalid transitions and repeated compensation
did not produce additional events.

The PaymentCompleted handler was tested directly.

Repeated handler calls returned the existing shipment
without publishing duplicate creation events.

RabbitMQ broker transport was not tested end to end.

## Kafka persistence

| Topic | Offset before restart | Offset after restart |
|---|---|---|
| auth-events | 1 | 1 |
| shipping-events | 3 | 3 |

All four events were consumed after Kafka pod replacement.
The Kafka PVC remained Bound.

## Final weighted load balancing

100 requests per microservice.

| Service | Upstream | Requests | HTTP |
|---|---|---|---|
| Auth | 10.244.0.33:8081 | 50 | 401 |
| Auth | 10.244.0.32:8081 | 30 | 401 |
| Auth | 10.244.0.31:8081 | 20 | 401 |
| Shipping | 10.244.0.35:9192 | 50 | 200 |
| Shipping | 10.244.0.36:9192 | 30 | 200 |
| Shipping | 10.244.0.34:9192 | 20 | 200 |

HTTP 401 is expected for an unauthenticated Auth profile.

Distribution: 50/30/20 for both services.

## Security checks

- DEBUG disabled on all six application replicas.
- JWT key length: 50 bytes.
- .env ignored by Git.
- Django system checks: no issues.
- NGINX configuration syntax: valid.

These checks do not constitute a complete security audit.

## Validation status

Individual implementation validated in the local
Minikube environment.

Full distributed Saga, RabbitMQ transport and CQRS
integration require collective validation.
