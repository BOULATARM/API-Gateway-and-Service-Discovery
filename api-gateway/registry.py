
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from urllib.parse import urlparse

router = APIRouter(prefix="/registry", tags=["Service Registry"])

# Registre partage avec le module Discovery
services: dict[str, str] = {}


class ServiceRegistration(BaseModel):
    name: str
    address: str


@router.post("/register")
def register_service(service: ServiceRegistration):
    name = service.name.strip().lower()
    address = service.address.strip().rstrip("/")
    parsed = urlparse(address)

    if not name or parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(
            status_code=400,
            detail="Nom ou adresse du service invalide"
        )

    # Protection pour les tests locaux du LAB
    if parsed.hostname not in ("localhost", "127.0.0.1", "auth-service", "shipping-service", "orders-service", "catalog-service","inventory-service", "payments-service"):
        raise HTTPException(
            status_code=400,
            detail="Seuls les services locaux sont autorises pour ce LAB"
        )

    services[name] = address

    return {
        "message": "Service registered successfully",
        "name": name,
        "address": address
    }


@router.get("/services")
def list_services():
    return {"services": services}

