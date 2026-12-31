"""Test rapide du service Order (JWT + base de donnees), à lancer DANS le conteneur ou sur le PC.

Utilisation dans Docker Compose :
    docker compose -f compose.lab8.yaml exec orders-service python smoke_test.py
Le jeton est fabriqué avec la variable JWT_SECRET déjà présente dans le conteneur :
aucun secret à copier.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

import jwt

BASE = os.environ.get("ORDER_URL", "http://127.0.0.1:8084")
SECRET = os.environ.get("JWT_SECRET")
if not SECRET:
    sys.exit("JWT_SECRET n'est pas défini : le service ne peut pas vérifier les jetons.")


def token(user, role, expired=False):
    now = int(time.time())
    exp = now - 60 if expired else now + 600
    return jwt.encode({"sub": user, "role": role, "iat": now - 120, "exp": exp},
                      SECRET, algorithm="HS256")


def call(method, path, tok=None, body=None):
    headers = {"Content-Type": "application/json"}
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


results = []


def check(name, got, expected):
    ok = got == expected
    results.append(ok)
    print(f"[{'OK ' if ok else 'ECHEC'}] {name} -> {got} (attendu {expected})")


client, other, admin = token("test-user-1", "CUSTOMER"), token("test-user-2", "CUSTOMER"), token("test-admin", "ADMIN")
LIST = "/api/orders?userId=test-user-1"

check("a) sans JWT", call("GET", LIST)[0], 401)
check("b) JWT invalide", call("GET", LIST, "abc")[0], 401)
check("b) JWT expire", call("GET", LIST, token("test-user-1", "CUSTOMER", expired=True))[0], 401)

body = {"customer": {"name": "Test", "address": "Rue 1", "city": "Casa"},
        "items": [{"productId": 1, "quantity": 1}]}
status, order = call("POST", "/api/orders", client, body)
check("d) client cree une commande", status, 201)
oid = order.get("id")
if not oid:
    sys.exit("Commande non creee : verifie la base de donnees (voir les logs).")
check("d) userId pris dans le jeton", order.get("userId"), "test-user-1")
check("d) client liste ses commandes", call("GET", LIST, client)[0], 200)
check("c) autre client lit cette commande", call("GET", f"/api/orders/{oid}", other)[0], 403)
check("c) client change le statut", call("PATCH", f"/api/orders/{oid}/status", client, {"status": "PAID"})[0], 403)
check("d) admin change le statut", call("PATCH", f"/api/orders/{oid}/status", admin, {"status": "PAID"})[0], 200)
check("d) client annule sa commande", call("POST", f"/api/orders/{oid}/cancel", client)[0], 200)

print(f"\n{sum(results)}/{len(results)} tests reussis")
sys.exit(0 if all(results) else 1)
