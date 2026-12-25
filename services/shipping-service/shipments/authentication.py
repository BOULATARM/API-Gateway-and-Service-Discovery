from dataclasses import dataclass

import jwt

from django.conf import settings
from rest_framework.authentication import (
    BaseAuthentication,
    get_authorization_header,
)
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission


@dataclass(frozen=True)
class JWTPrincipal:
    id: str
    role: str

    @property
    def is_authenticated(self):
        return True


class JWTAuthentication(BaseAuthentication):

    def authenticate(self, request):
        header = get_authorization_header(request).split()

        if not header:
            return None

        if header[0].lower() != b"bearer":
            return None

        if len(header) != 2:
            raise AuthenticationFailed("Invalid token format.")

        if not settings.JWT_SECRET_KEY:
            raise AuthenticationFailed(
                "JWT verification is not configured."
            )

        try:
            token = header[1].decode("utf-8")

            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=["HS256"],
                options={
                    "require": ["sub", "role", "iat", "exp"]
                },
            )

        except jwt.ExpiredSignatureError:
            raise AuthenticationFailed("Token expired.")

        except (jwt.InvalidTokenError, UnicodeDecodeError):
            raise AuthenticationFailed("Invalid token.")

        subject = payload["sub"]
        role = payload["role"]

        if not isinstance(subject, str) or not subject.strip():
            raise AuthenticationFailed("Invalid subject.")

        if not isinstance(role, str) or not role.strip():
            raise AuthenticationFailed("Invalid role.")

        principal = JWTPrincipal(
            id=subject,
            role=role,
        )

        return principal, payload

    def authenticate_header(self, request):
        return "Bearer"


class IsShippingAdmin(BasePermission):

    message = "Insufficient permissions."

    def has_permission(self, request, view):
        return (
            isinstance(request.user, JWTPrincipal)
            and request.user.role == "ADMIN"
        )


@dataclass(frozen=True)
class OrderServicePrincipal:
    id: str = "order-service"

    @property
    def is_authenticated(self):
        return True


class OrderServiceAuthentication(BaseAuthentication):

    def authenticate(self, request):
        header = get_authorization_header(request).split()

        if not header or header[0].lower() != b"bearer":
            return None

        if len(header) != 2:
            raise AuthenticationFailed("Invalid token format.")

        try:
            token = header[1].decode("utf-8")
            token_header = jwt.get_unverified_header(token)
        except (jwt.InvalidTokenError, UnicodeDecodeError):
            raise AuthenticationFailed("Invalid token.")

        if token_header.get("typ") != "service+jwt":
            return None

        if request.META.get("REMOTE_ADDR") != "127.0.0.1":
            raise AuthenticationFailed(
                "Trusted local proxy required."
            )

        if request.META.get("HTTP_X_MTLS_VERIFIED") != "SUCCESS":
            raise AuthenticationFailed(
                "Verified mTLS connection required."
            )

        if request.META.get("HTTP_X_MTLS_IDENTITY") != "CN=order-service":
            raise AuthenticationFailed(
                "Invalid mTLS client identity."
            )

        secret = settings.ORDER_SERVICE_JWT_SECRET

        if not secret or secret == settings.JWT_SECRET_KEY:
            raise AuthenticationFailed(
                "Service authentication is not configured."
            )

        try:
            payload = jwt.decode(
                token,
                secret,
                algorithms=["HS256"],
                issuer="order-service",
                audience="shipping-service",
                options={
                    "require": [
                        "iss", "sub", "aud",
                        "scope", "iat", "exp"
                    ]
                },
            )

        except jwt.ExpiredSignatureError:
            raise AuthenticationFailed("Service token expired.")

        except jwt.InvalidTokenError:
            raise AuthenticationFailed("Invalid service token.")

        if payload["sub"] != "order-service":
            raise AuthenticationFailed("Invalid service identity.")

        if payload["scope"] != "shipping:status:read":
            raise AuthenticationFailed("Invalid service scope.")

        issued_at = payload["iat"]
        expires_at = payload["exp"]

        if type(issued_at) is not int or type(expires_at) is not int:
            raise AuthenticationFailed("Invalid token timestamps.")

        if not 1 <= expires_at - issued_at <= 60:
            raise AuthenticationFailed("Invalid token lifetime.")

        return OrderServicePrincipal(), payload

    def authenticate_header(self, request):
        return "Bearer"


class IsShippingAdminOrOrderReader(BasePermission):

    message = "Insufficient permissions."

    def has_permission(self, request, view):
        if isinstance(request.user, JWTPrincipal):
            return request.user.role == "ADMIN"

        return (
            isinstance(request.user, OrderServicePrincipal)
            and request.method == "GET"
        )
