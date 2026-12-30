"""Les 3 tests de Q10 (certificat valide / sans certificat / certificat non fiable)."""
import os

import requests

from shipping_client import ShippingError, get_shipment_status, make_technical_token

URL = os.environ["SHIPPING_MTLS_URL"].rstrip("/") + "/api/shipments/order/42"
CA = os.environ["SHIPPING_CA_CERT"]


def appel(cert):
    """Même appel que le client Order, mais avec le certificat qu'on choisit."""
    try:
        r = requests.get(URL, headers={"Authorization": f"Bearer {make_technical_token()}"},
                         cert=cert, verify=CA, timeout=5)
        return f"réponse HTTP {r.status_code} : {r.text.strip()}"
    except requests.exceptions.RequestException as exc:
        return f"CONNEXION REFUSÉE ({type(exc).__name__})"


print("Test 1 - certificat client valide (attendu : 200)")
try:
    print("   ->", get_shipment_status("42"))
except ShippingError as exc:
    print("   -> ERREUR :", exc)

print("Test 2 - SANS certificat client (attendu : refus)")
print("   ->", appel(None))

bad = os.environ.get("BAD_CLIENT_CERT")
if bad:
    print("Test 3 - certificat client NON fiable, signé par une autre CA (attendu : refus)")
    print("   ->", appel((bad, os.environ["BAD_CLIENT_KEY"])))
