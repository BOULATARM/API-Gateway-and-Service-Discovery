"""Client mTLS d'Order vers Shipping (Lab 9, Q9).

Order prouve son identité de deux façons :
  1. un certificat client (CN=order-service) signé par la CA du labo ;
  2. un JWT technique de 60 s maximum, signé avec une clé dédiée.
Tout est lu dans des variables d'environnement (jamais de secret dans le code).
"""
import os
import time

import jwt
import requests


class ShippingError(Exception):
    """Shipping est injoignable, ou la sécurité a refusé la connexion."""


def _setting(name):
    value = os.environ.get(name)
    if not value:
        raise ShippingError(f"Configuration manquante : {name}")
    return value


def make_technical_token(lifetime=30):
    """JWT technique : iss/sub=order-service, aud=shipping-service, 60 s max."""
    now = int(time.time())
    payload = {
        "iss": "order-service",
        "sub": "order-service",
        "aud": "shipping-service",
        "scope": "shipping:status:read",
        "iat": now,
        "exp": now + min(lifetime, 60),
    }
    return jwt.encode(
        payload,
        _setting("ORDER_SERVICE_JWT_SECRET"),
        algorithm="HS256",
        headers={"typ": "service+jwt"},
    )


def get_shipment_status(order_id, timeout=5):
    """Retourne {"orderId":..., "status":...}, ou None si aucune expédition."""
    base = _setting("SHIPPING_MTLS_URL").rstrip("/")
    url = f"{base}/api/shipments/order/{order_id}"
    try:
        resp = requests.get(
            url,
            headers={"Authorization": f"Bearer {make_technical_token()}"},
            cert=(_setting("SHIPPING_CLIENT_CERT"), _setting("SHIPPING_CLIENT_KEY")),
            verify=_setting("SHIPPING_CA_CERT"),  # vérifie aussi le nom du serveur
            timeout=timeout,
        )
    except requests.exceptions.SSLError as exc:
        raise ShippingError(f"Échec TLS (certificat refusé ou non fiable) : {exc}")
    except requests.exceptions.RequestException as exc:
        raise ShippingError(f"Shipping injoignable : {exc}")

    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        raise ShippingError(f"Shipping a répondu {resp.status_code}")
    return resp.json()
