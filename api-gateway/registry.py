import os
import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from urllib.parse import urlparse

router = APIRouter(
    prefix="/registry",
    tags=["Service Registry"]
)

ALLOWED_HOSTS = {
    "localhost",
    "127.0.0.1",
    "auth-service",
    "shipping-service",
    "orders-service",
    "catalog-service",
    "inventory-service",
    "payments-service",
}

ALLOW_DYNAMIC_REGISTRATION = (
    os.getenv(
        "GATEWAY_ALLOW_DYNAMIC_REGISTRATION",
        "true"
    ).lower() == "true"
)

services: dict[str, str] = {}


class ServiceRegistration(BaseModel):
    name: str
    address: str


def validate_service(name: str, address: str):

    name = name.strip().lower()
    address = address.strip().rstrip("/")
    parsed = urlparse(address)

    if (
        not name
        or parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Invalid service name or address")

    if parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError("Service host is not allowed")

    return name, address


def initialize_services():

    raw = os.getenv("GATEWAY_STATIC_SERVICES", "{}")
    configured = json.loads(raw)

    if not isinstance(configured, dict):
        raise ValueError(
            "GATEWAY_STATIC_SERVICES must be a JSON object"
        )

    for name, address in configured.items():

        if not isinstance(name, str) or not isinstance(address, str):
            raise ValueError("Invalid static service configuration")

        name, address = validate_service(name, address)

        services[name] = address

        print(f"REGISTERED STATIC SERVICE: {name}")


initialize_services()


@router.post("/register")
def register_service(service: ServiceRegistration):

    if not ALLOW_DYNAMIC_REGISTRATION:
        raise HTTPException(
            status_code=403,
            detail="Dynamic registration is disabled"
        )

    try:
        name, address = validate_service(
            service.name,
            service.address
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    services[name] = address

    return {
        "message": "Service registered successfully",
        "name": name,
        "address": address,
    }


@router.get("/services")
def list_services():
    return {"services": services}
