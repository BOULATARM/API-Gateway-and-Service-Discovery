from oauth2_provider.scopes import SettingsScopes


CLIENT_SCOPES = {
    "accounting-client": {
        "payments:read",
    },
    "inventory-client": {
        "inventory:read",
        "inventory:write",
    },
    "supplier-client": {
        "products:write",
    },
}


class ClientScopes(SettingsScopes):

    def get_available_scopes(
        self, application=None, request=None, *args, **kwargs
    ):
        if application is None:
            return []

        allowed = CLIENT_SCOPES.get(
            application.client_id, set()
        )

        configured = super().get_available_scopes(
            application=application,
            request=request,
            *args,
            **kwargs
        )

        return sorted(set(configured) & allowed)

    def get_default_scopes(
        self, application=None, request=None, *args, **kwargs
    ):
        return []
