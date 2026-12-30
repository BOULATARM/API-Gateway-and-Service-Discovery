"""Fabrique un jeton JWT de TEST pour essayer le service Order (Lab 9, Q7).

Exemples :
  python make_token.py --user user-1 --role CUSTOMER
  python make_token.py --user admin-1 --role ADMIN
  python make_token.py --user user-1 --role CUSTOMER --expired
  python make_token.py --user user-1 --role CUSTOMER --secret mauvaise-cle
Le secret vient de la variable JWT_SECRET (ou de --secret).
"""
import argparse
import os
import time

import jwt

p = argparse.ArgumentParser()
p.add_argument("--user", required=True)
p.add_argument("--role", default="CUSTOMER")
p.add_argument("--minutes", type=int, default=60)
p.add_argument("--expired", action="store_true", help="jeton deja expire")
p.add_argument("--secret", default=os.getenv("JWT_SECRET", ""))
p.add_argument("--issuer", default=os.getenv("JWT_ISSUER", ""))
a = p.parse_args()
if not a.secret:
    raise SystemExit("Definis JWT_SECRET ou utilise --secret")

now = int(time.time())
claims = {"sub": a.user, "role": a.role, "iat": now,
          "exp": now - 60 if a.expired else now + a.minutes * 60}
if a.issuer:
    claims["iss"] = a.issuer
token = jwt.encode(claims, a.secret, algorithm="HS256")
print(token if isinstance(token, str) else token.decode())
