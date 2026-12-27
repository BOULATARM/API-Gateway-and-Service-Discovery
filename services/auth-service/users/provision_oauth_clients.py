from pathlib import Path

from django.contrib.auth.hashers import check_password
from django.db import transaction

from oauth2_provider.models import get_application_model

from users.oauth_scopes import CLIENT_SCOPES
from users.oauth_introspection import RESOURCE_SERVER_SCOPES


Application = get_application_model()

client_ids = sorted(
    set(CLIENT_SCOPES) | set(RESOURCE_SERVER_SCOPES)
)

secret_directory = Path("/etc/oauth-clients")


@transaction.atomic
def provision_clients():

    for client_id in client_ids:

        secret = (
            secret_directory / client_id
        ).read_text(encoding="utf-8").strip()

        if len(secret) < 43:
            raise RuntimeError(
                f"Invalid secret length: {client_id}"
            )

        application = Application.objects.filter(
            client_id=client_id
        ).first()

        if application is not None:

            if (
                application.client_type
                != Application.CLIENT_CONFIDENTIAL
                or application.authorization_grant_type
                != Application.GRANT_CLIENT_CREDENTIALS
                or not application.hash_client_secret
                or not check_password(
                    secret, application.client_secret
                )
            ):
                raise RuntimeError(
                    f"Configuration mismatch: {client_id}"
                )

            print(f"VERIFIED: {client_id}")
            continue

        application = Application.objects.create(
            name=client_id,
            client_id=client_id,
            client_secret=secret,
            hash_client_secret=True,
            client_type=Application.CLIENT_CONFIDENTIAL,
            authorization_grant_type=(
                Application.GRANT_CLIENT_CREDENTIALS
            ),
        )

        application.refresh_from_db()

        if (
            application.client_secret == secret
            or not check_password(
                secret, application.client_secret
            )
        ):
            raise RuntimeError(
                f"Secret hashing failed: {client_id}"
            )

        print(f"CREATED: {client_id}")


provision_clients()

print("PASS: All OAuth2 clients provisioned")
