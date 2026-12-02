
from fastapi import HTTPException
from registry import services

# Prefixes publics -> noms logiques des microservices
SERVICE_NAMES = {
    "auth": "auth-service",
    "catalog": "catalog-service",
    "inventory": "inventory-service",
    "orders": "orders-service",
    "payments": "payments-service",
    "shipping": "shipping-service",
}


def resolve_service(prefix: str) -> str:
    service_name = SERVICE_NAMES.get(prefix)

    if service_name is None:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown service: {prefix}"
        )

    address = services.get(service_name)

    if address is None:
        raise HTTPException(
            status_code=503,
            detail=f"Service unavailable: {service_name}"
        )

    return address
