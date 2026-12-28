# DSBD - Microservices Architecture

## LAB9 - Resilience and Security of Microservices

Master Big Data and Data Science.

Current individual scope: Auth Service, Shipping Service,
API Gateway and Kubernetes infrastructure.

Branch: mouad/lab9-auth-shipping

## 1. Current architecture

The LAB9 validation environment runs on Minikube.

Two independent application access paths are available:

- FastAPI Gateway with a static service registry.
- NGINX reverse proxy using Kubernetes Service DNS names.

Auth and Shipping independently enforce JWT authentication
and authorization.

Additional dedicated security interfaces provide OAuth2
over HTTPS and mutual TLS for internal communication.

## 2. Deployed components

| Component | Image | Service port |
|---|---|---|
| Auth | dsbd-auth:lab9-oauth2-v8 | 8081 |
| Shipping | dsbd-shipping:lab9-mtls | 9192 |
| Gateway | dsbd-gateway:lab9-v2 | 8080 |
| NGINX | nginx:stable | 80 |
| PostgreSQL | postgres:17 | 5432 |
| Kafka | apache/kafka:4.4.0 | 9092, 9093 |

Dedicated security services:

| Kubernetes Service | Port | Security |
|---|---:|---|
| auth-oauth-service | 9443 | HTTPS and OAuth2 |
| shipping-mtls-service | 9443 | Mutual TLS and technical JWT |

All listed Kubernetes Services use ClusterIP.

Auth and Shipping include NGINX security sidecars.

## 3. LAB9 Problem 1 - Resilience

Horizontal Pod Autoscaling is configured for Auth and Shipping.

- Minimum replicas: 1.
- Maximum replicas: 6.
- Application container CPU request: 200m.
- Target CPU utilization: 70 percent.
- Kubernetes Metrics Server provides resource metrics.

Normal and flash-sale load tests were executed.

Scale-up and scale-down behavior was observed.

The experimental conditions and differences from the
theoretical workload are documented separately.

See [HPA validation](docs/LAB9_HPA_VALIDATION.md).

## 4. LAB9 Problem 2 - JWT Security

Auth issues signed JWT access tokens.

Auth and Shipping independently validate authentication
and authorization requirements.

Shipping administrative operations require ADMIN permissions.

Technical Order Service access uses a dedicated service JWT
with restricted scope, audience and lifetime.

The Gateway forwards Authorization headers.

Direct access to protected backend endpoints does not
bypass application-level authentication.

See [JWT validation](docs/LAB9_JWT_VALIDATION.md).

## 5. LAB9 Problem 3 - Mutual TLS

Shipping exposes a dedicated HTTPS interface on port 9443.

The interface requires a trusted client certificate and
the authorized Order Service identity.

A separate technical JWT is also required.

The Django backend listens on loopback behind NGINX.

Certificate generation, Kubernetes Secret provisioning,
certificate rotation and negative security tests are documented.

See [mTLS validation](docs/LAB9_MTLS_VALIDATION.md).

## 6. LAB9 Problem 4 - OAuth2

Auth acts as the OAuth2 Authorization Server.

The Client Credentials grant is used for confidential
machine-to-machine clients.

| External client | Authorized scopes |
|---|---|
| accounting-client | payments:read |
| inventory-client | inventory:read inventory:write |
| supplier-client | products:write |

OAuth2 endpoints:

- POST /oauth/token/
- POST /oauth/introspect/

Access tokens are opaque and expire after 300 seconds.

Resource Servers authenticate before introspecting tokens.

The Authorization Server enforces client and Resource Server
scope restrictions.

OAuth2 endpoints are available through HTTPS on port 9443
and are blocked on the regular HTTP interface.

See [OAuth2 validation](docs/LAB9_OAUTH2_VALIDATION.md).

## 7. Gateway configuration

The Kubernetes Gateway initializes its registry from
GATEWAY_STATIC_SERVICES.

Registered services:

- auth-service: http://auth-service:8081
- shipping-service: http://shipping-service:9192

Dynamic registration is disabled in the LAB9 deployment.

Gateway routes include:

- GET /health
- GET /registry/services
- /auth/api/auth/login
- /auth/api/auth/me
- /shipping/api/shipments

Other service prefixes exist but require collective
integration and registration.

The NGINX reverse proxy separately forwards:

- /api/auth/ to Auth.
- /api/shipments to Shipping.

## 8. Validation results

Individual audit performed on 2026-12-28.

| Test category | Passed | Failed |
|---|---:|---:|
| JWT regression | 40 | 0 |
| mTLS network validation | 11 | 0 |
| OAuth2 regression | 42 | 0 |
| OAuth2 network validation | 25 | 0 |
| OAuth2 TLS validation | 2 | 0 |
| Total | 120 | 0 |

These numbers represent successful test executions,
not necessarily 120 distinct test cases.

HPA load tests are documented separately.

PostgreSQL and Kafka persistent volumes remained Bound.

Eight shipment records were preserved during the audit.

Temporary security audit Pods were removed.

## 9. Existing environment startup

From PowerShell, start the existing Minikube profile:

    minikube start

Verify the environment:

    kubectl get deployments
    kubectl get pods
    kubectl get services
    kubectl get pvc
    kubectl get hpa

Inspect Gateway health using a separate terminal:

    kubectl port-forward service/gateway-service 8080:8080

Then run:

    Invoke-RestMethod http://localhost:8080/health
    Invoke-RestMethod http://localhost:8080/registry/services

Inspect the existing NGINX interface:

    kubectl port-forward service/nginx-service 8088:80

These commands resume and inspect an already provisioned
environment. They do not constitute a fresh installation.

A new environment requires container images, database
initialization, migrations, certificates and Kubernetes Secrets.

## 10. Security and persistent data

Private keys, client credentials, local environment files
and database backups must not be committed.

Kubernetes Secrets are provisioned separately.

Use the dedicated validation documents for security
configuration and certificate requirements.

Do not delete persistent volumes during normal shutdown.

To stop the existing environment safely:

    minikube stop

## 11. Documentation

| Topic | Document |
|---|---|
| HPA | [LAB9 HPA validation](docs/LAB9_HPA_VALIDATION.md) |
| JWT | [LAB9 JWT validation](docs/LAB9_JWT_VALIDATION.md) |
| Mutual TLS | [LAB9 mTLS validation](docs/LAB9_MTLS_VALIDATION.md) |
| OAuth2 | [LAB9 OAuth2 validation](docs/LAB9_OAUTH2_VALIDATION.md) |

LAB8 documentation remains available under docs/.

## 12. Remaining collective integration

The individual Auth and Shipping scope has been validated.

The following items require collective application-level
integration:

- Actual Order Service communication using mTLS.
- Frontend JWT transmission and authorization handling.
- JWT validation across the remaining microservices.
- Payment, Inventory and Catalog OAuth2 integration.
- Endpoint-level business authorization.
- Supplier product ownership enforcement.

Catalog and Order source directories exist in the repository
but were not deployed in the individual Kubernetes audit.

Payment and Inventory were not deployed in this environment.

Docker Compose files are retained for previous lab stages.
Full LAB9 security compatibility under Compose has not
been validated.

Production improvements include automated secret and
certificate rotation, network policies and production-grade
application servers.

## 13. Historical LAB5 documentation

The following original README content is preserved for
historical reference.

Its dynamic registration, local SQLite and startup
instructions must not be confused with the current
LAB9 Kubernetes configuration.

---

# LAB 5 - API Gateway & Service Discovery

## Description

Implémentation d'une API Gateway avec FastAPI et d'un Service Registry dynamique pour une architecture e-commerce basée sur des microservices.

Projet réalisé dans le cadre du Master DSBD.

## Architecture

Client / Postman
        |
        v
API Gateway - FastAPI (8080)
        |
        +-- Auth Service - Django (8081)
        |
        +-- Shipping Service - Django (9192)

La Gateway utilise un registre en mémoire pour résoudre les adresses des services.

## Technologies

- Python 3.12
- FastAPI, Uvicorn, HTTPX
- Django REST Framework
- SQLite
- RabbitMQ et Pika
- Git et GitHub

## Installation

Depuis PowerShell, à la racine du dépôt :

```text
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r api-gateway\requirements.txt
.\.venv\Scripts\python.exe -m pip install -r services\auth-service\requirements.txt
.\.venv\Scripts\python.exe -m pip install -r services\shipping-service\requirements.txt



```
## Démarrage des microservices

Ouvrir trois terminaux PowerShell différents.

### Auth (port 8081)

Depuis la racine du projet :

    cd services\auth-service
    $env:DJANGO_SECRET_KEY = & "..\..\.venv\Scripts\python.exe" -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
    ..\..\.venv\Scripts\python.exe manage.py migrate
    ..\..\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8081 --noreload

### Shipping (port 9192)

Depuis la racine du projet :

    cd services\shipping-service
    $env:DJANGO_SECRET_KEY = & "..\..\.venv\Scripts\python.exe" -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
    ..\..\.venv\Scripts\python.exe manage.py migrate
    ..\..\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:9192 --noreload

### API Gateway (port 8080)

Depuis la racine du projet :

    cd api-gateway
    ..\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8080

## Service Registry

Enregistrer les deux services dans un terminal PowerShell :

    $services = @(
        @{ name = "auth-service"; address = "http://127.0.0.1:8081" },
        @{ name = "shipping-service"; address = "http://127.0.0.1:9192" }
    )

    foreach ($service in $services) {
        Invoke-RestMethod -Uri "http://127.0.0.1:8080/registry/register" -Method POST -ContentType "application/json" -Body ($service | ConvertTo-Json)
    }

Consulter le registre :

    Invoke-RestMethod http://127.0.0.1:8080/registry/services

Le Registry fonctionne en mémoire. Les services doivent être réenregistrés après chaque redémarrage de la Gateway.

## Endpoints

| Méthode | Route Gateway |
|---|---|
| GET | /health |
| POST | /registry/register |
| GET | /registry/services |
| POST | /auth/api/auth/login |
| GET | /auth/api/auth/me |
| GET | /shipping/api/shipments |
| GET | /shipping/api/shipments/order/{order_id} |

## Tests validés

- Gateway Health : HTTP 200.
- Enregistrement Auth et Shipping : réussi.
- GET Auth Login via Gateway : HTTP 405 attendu.
- GET Shipping via Gateway : HTTP 200.
- POST Auth avec identifiants invalides : HTTP 401.
- Service indisponible : HTTP 503.
- Changement de port Shipping avec réenregistrement : validé.

## RabbitMQ

Shipping contient le Consumer RabbitMQ développé pendant le LAB 4 :

`services/shipping-service/shipments/management/commands/consume_payments.py`

RabbitMQ est nécessaire pour exécuter le Consumer, mais pas pour les tests HTTP de l'API Gateway.

## Collaboration

Ce dépôt est destiné à quatre étudiants.

Les autres microservices à intégrer sont :

- Catalog
- Inventory
- Orders
- Payments

Chaque étudiant peut travailler sur une branche Git et proposer une Pull Request vers `main`.

## Limites

- Service Registry en mémoire.
- Enregistrement manuel des services.
- Tests réalisés localement sans Docker.
- Intégration du frontend et des quatre autres services à terminer.
- Configuration de développement uniquement.
