import hashlib
import hmac
import base64
import binascii
from urllib.parse import unquote_plus

from django.contrib.auth.hashers import check_password
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from oauth2_provider.models import (
    get_application_model,
    get_access_token_model,
)

from .oauth_scopes import CLIENT_SCOPES


Application = get_application_model()
AccessToken = get_access_token_model()


RESOURCE_SERVER_SCOPES = {
    "payments-resource-server": {
        "payments:read",
    },
    "inventory-resource-server": {
        "inventory:read",
        "inventory:write",
    },
    "catalog-resource-server": {
        "products:write",
    },
}


def oauth_response(data, status=200):
    response = JsonResponse(data, status=status)
    response["Cache-Control"] = "no-store"
    response["Pragma"] = "no-cache"

    if status == 401:
        response["WWW-Authenticate"] = (
            'Basic realm="oauth-introspection"'
        )

    return response


def authenticate_resource_server(request):
    authorization = request.headers.get(
        "Authorization", ""
    )

    parts = authorization.split()

    if len(parts) != 2 or parts[0].lower() != "basic":
        return None

    try:
        decoded = base64.b64decode(
            parts[1], validate=True
        ).decode("utf-8")

        client_id, client_secret = map(
            unquote_plus, decoded.split(":", 1)
        )

    except (ValueError, UnicodeError, binascii.Error):
        return None

    if not client_secret:
        return None

    if client_id not in RESOURCE_SERVER_SCOPES:
        return None

    application = Application.objects.filter(
        client_id=client_id,
        client_type=Application.CLIENT_CONFIDENTIAL,
        authorization_grant_type=(
            Application.GRANT_CLIENT_CREDENTIALS
        ),
        hash_client_secret=True,
    ).first()

    if application is None:
        return None

    if not check_password(
        client_secret, application.client_secret
    ):
        return None

    return application


@csrf_exempt
@require_POST
def introspect_token(request):
    resource_server = authenticate_resource_server(
        request
    )

    if resource_server is None:
        return oauth_response(
            {"error": "invalid_client"}, status=401
        )

    if request.content_type != (
        "application/x-www-form-urlencoded"
    ):
        return oauth_response(
            {"error": "invalid_request"}, status=400
        )

    tokens = request.POST.getlist("token")

    if len(tokens) != 1 or not tokens[0]:
        return oauth_response(
            {"error": "invalid_request"}, status=400
        )

    token_value = tokens[0]

    if (
        len(token_value) > 4096
        or not token_value.isascii()
        or any(
            ord(char) < 33 or ord(char) > 126
            for char in token_value
        )
    ):
        return oauth_response({"active": False})

    checksum = hashlib.sha256(
        token_value.encode("utf-8")
    ).hexdigest()

    token = AccessToken.objects.select_related(
        "application"
    ).filter(
        token_checksum=checksum
    ).first()

    if token is not None and not hmac.compare_digest(
        token.token, token_value
    ):
        return oauth_response({"active": False})

    if token is None or not token.is_valid():
        return oauth_response({"active": False})

    application = token.application

    if application is None:
        return oauth_response({"active": False})

    if (
        application.client_type
        != Application.CLIENT_CONFIDENTIAL
        or application.authorization_grant_type
        != Application.GRANT_CLIENT_CREDENTIALS
    ):
        return oauth_response({"active": False})

    token_scopes = set(token.scope.split())

    client_scopes = CLIENT_SCOPES.get(
        application.client_id, set()
    )

    resource_scopes = RESOURCE_SERVER_SCOPES[
        resource_server.client_id
    ]

    if (
        not token_scopes
        or not token_scopes.issubset(client_scopes)
        or not token_scopes.issubset(resource_scopes)
    ):
        return oauth_response({"active": False})

    # Fail closed for explicit resource indicators
    # until URI-based audience validation is configured.
    if token.resource:
        return oauth_response({"active": False})

    return oauth_response({
        "active": True,
        "client_id": application.client_id,
        "scope": " ".join(sorted(token_scopes)),
        "token_type": "Bearer",
        "exp": int(token.expires.timestamp()),
    })
