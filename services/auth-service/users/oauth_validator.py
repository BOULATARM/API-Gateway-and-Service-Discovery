from oauth2_provider.oauth2_validators import OAuth2Validator

from .oauth_scopes import CLIENT_SCOPES


class Lab9OAuth2Validator(OAuth2Validator):

    def validate_grant_type(
        self, client_id, grant_type, client,
        request, *args, **kwargs
    ):
        if grant_type != "client_credentials":
            return False

        if client is None:
            return False

        if client.client_type != "confidential":
            return False

        if client.client_id not in CLIENT_SCOPES:
            return False

        return super().validate_grant_type(
            client_id,
            grant_type,
            client,
            request,
            *args,
            **kwargs
        )

    def validate_scopes(
        self, client_id, scopes, client,
        request, *args, **kwargs
    ):
        if not scopes:
            return False

        return super().validate_scopes(
            client_id,
            scopes,
            client,
            request,
            *args,
            **kwargs
        )
