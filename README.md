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
