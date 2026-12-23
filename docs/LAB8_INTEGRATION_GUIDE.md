# LAB8 - Integration Guide

## 1. Purpose

This guide describes the integration environment prepared for
Auth, Shipping and the remaining e-commerce microservices.

The LAB8 environment is independent from the previous LAB6
Docker Compose configuration.

## 2. Prerequisites

- Git
- Docker Desktop
- Docker Compose
- PowerShell
- Access to the shared GitHub repository

## 3. Clone the repository

git clone https://github.com/BOULATARM/API-Gateway-and-Service-Discovery.git

cd API-Gateway-and-Service-Discovery

## 4. Environment configuration

Copy .env.example to .env only if .env does not already exist.

Configure the following variables:

- AUTH_SECRET_KEY
- SHIPPING_SECRET_KEY
- RABBITMQ_USER
- RABBITMQ_PASSWORD
- LAB8_POSTGRES_PASSWORD

Use strong secrets and never commit the .env file.

For Catalog integration, MSOA_JWT_SECRET must contain the
standard Base64 encoding of the same raw bytes used by
AUTH_SECRET_KEY.

Base64 encoding is not encryption.

## 5. Start LAB8

docker compose -f compose.lab8.yaml config --quiet

docker compose -f compose.lab8.yaml up -d --build

docker compose -f compose.lab8.yaml ps -a

The migration and Kafka initialization containers must
complete with exit code 0.

## 6. Infrastructure

| Component | Internal address |
|---|---|
| API Gateway | gateway:8080 |
| Auth | auth-service:8081 |
| Shipping | shipping-service:9192 |
| PostgreSQL | postgres:5432 |
| Kafka | kafka:9092 |
| RabbitMQ | rabbitmq:5672 |

Docker network: dsbd-lab8_default

Host Gateway URL:

http://127.0.0.1:18091

## 7. PostgreSQL

Image: postgres:17

Databases:

- auth_db
- shipping_db

The databases are logically separated but currently share
one PostgreSQL instance and one database account.

The initialization SQL runs when a new PostgreSQL volume
is initialized.

Django migrations run through dedicated initialization
containers.

The Compose environment uses its own persistent volume.
It does not automatically import Kubernetes or LAB6 data.

## 8. Persistent volumes

- postgres_data
- kafka_data
- rabbitmq_data

Do not remove these volumes unless a complete reset
is explicitly required.

## 9. Kafka

Image: apache/kafka:4.4.0

Bootstrap servers: kafka:9092

Topics:

- auth-events
- shipping-events
- catalog-events

Each topic is initialized with one partition and a
replication factor of one.

This configuration is intended for development and testing,
not high availability.

## 10. RabbitMQ

Shipping consumes messages from:

shipping.payment_completed

Invalid messages are routed to:

shipping.payment_completed.dlq

The PaymentCompleted contract must be respected by
the Payment service.

Duplicate payment messages must not create duplicate shipments.

## 11. Gateway endpoints

Auth:

POST /auth/api/auth/register/
POST /auth/api/auth/login/
GET  /auth/api/auth/me/
POST /auth/api/auth/logout/

Shipping:

GET   /shipping/api/shipments
POST  /shipping/api/shipments
GET   /shipping/api/shipments/order/{orderId}
PATCH /shipping/api/shipments/{shipmentId}/status

Gateway health:

GET /health

Service registry:

GET /registry/services

## 12. Connect additional microservices

Each additional microservice must:

1. Join the LAB8 Docker network.
2. Use a unique service name and database.
3. Configure its infrastructure dependencies.
4. Expose its documented REST endpoints.
5. Register its internal address with the Gateway.
6. Publish its agreed Kafka events after successful commits.
7. Implement the required Saga compensation operations.
8. Provide integration tests.

Gateway service names already recognized include:

- catalog-service
- orders-service
- inventory-service
- payments-service

Additional services are not automatically deployed by
the current LAB8 Compose file.

## 13. Verify the environment

docker compose -f compose.lab8.yaml ps -a

Invoke-RestMethod -Uri "http://127.0.0.1:18091/health"

Invoke-RestMethod -Uri "http://127.0.0.1:18091/registry/services"

## 14. Stop and resume

Stop:

docker compose -f compose.lab8.yaml stop

Resume:

docker compose -f compose.lab8.yaml up -d

Persistent volumes are preserved.

## 15. Known limitations

- PostgreSQL and Kafka use single instances.
- Kafka publication is best effort without a transactional outbox.
- Django development servers are used.
- Kafka communication is not encrypted.
- Shipping endpoints require additional authorization hardening.
- Historical data is not automatically backfilled into Kafka.
- Kubernetes Auth images require an update for the latest JWT changes.
- Catalog has a confirmed first-publication timeout at cold start.
- The complete distributed Saga remains a collective task.
- The CQRS read model, consumer and dashboard remain collective tasks.

## 16. Scope

Auth and Shipping integration has been implemented and tested.

Catalog JWT interoperability has been tested using the
published Catalog Docker image.

The complete e-commerce integration is not yet validated.