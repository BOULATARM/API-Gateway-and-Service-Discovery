"""Verification des jetons JWT dans le service Order (Lab 9, Q6).

Le service Order verifie lui-meme chaque jeton : signature, expiration, emetteur.
Il n'appelle jamais le service Auth. Meme si une requete contourne la Gateway,
Order refuse de repondre sans jeton valide.

Variables d'environnement (a mettre d'accord avec le service Auth) :
  JWT_SECRET      cle de signature partagee (OBLIGATOIRE, jamais dans GitHub)
  JWT_ALGORITHM   HS256 par defaut
  JWT_ISSUER      emetteur attendu (claim "iss") ; vide = non verifie
  JWT_USER_CLAIM  nom du claim qui contient l'id utilisateur (defaut : sub)
  JWT_ROLE_CLAIM  nom du claim qui contient le role (defaut : role)
  JWT_ADMIN_ROLE  valeur du role administrateur (defaut : ADMIN)
"""
import os
from functools import wraps

import jwt
from flask import g, jsonify, request


def _cfg(name, default=""):
    return os.getenv(name, default)


def _error(message, status):
    return jsonify({"message": message, "error": message}), status


def _read_token():
    header = request.headers.get("Authorization", "")
    parts = header.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return None


def _decode(token):
    secret = _cfg("JWT_SECRET")
    if not secret:
        raise RuntimeError("JWT_SECRET is not configured.")
    issuer = _cfg("JWT_ISSUER") or None
    return jwt.decode(
        token,
        secret,
        algorithms=[_cfg("JWT_ALGORITHM", "HS256")],   # liste fixe : pas d'algorithme choisi par l'attaquant
        issuer=issuer,
        options={"require": ["exp"], "verify_iss": issuer is not None},
    )


def _roles(claims):
    value = claims.get(_cfg("JWT_ROLE_CLAIM", "role"), [])
    if isinstance(value, str):
        value = [value]
    return [str(r).upper() for r in value]


def jwt_required(view):
    """401 si pas de jeton valide. Sinon remplit g.user_id, g.roles, g.is_admin."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        token = _read_token()
        if token is None:
            return _error("Authentication required.", 401)
        try:
            claims = _decode(token)
        except jwt.ExpiredSignatureError:
            return _error("Token expired.", 401)
        except jwt.InvalidTokenError:
            return _error("Invalid token.", 401)
        except RuntimeError:
            return _error("Server security is not configured.", 500)
        user_id = claims.get(_cfg("JWT_USER_CLAIM", "sub"))
        if not user_id:
            return _error("Invalid token.", 401)
        g.user_id = str(user_id)
        g.roles = _roles(claims)
        g.is_admin = _cfg("JWT_ADMIN_ROLE", "ADMIN").upper() in g.roles
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    """401 si pas de jeton valide, 403 si le jeton n'est pas celui d'un administrateur."""
    @jwt_required
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not g.is_admin:
            return _error("Forbidden: administrator role required.", 403)
        return view(*args, **kwargs)
    return wrapper


def owns(order_user_id):
    """Vrai si l'utilisateur du jeton est le proprietaire, ou un administrateur."""
    return g.is_admin or str(order_user_id) == g.user_id
