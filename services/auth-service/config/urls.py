from django.contrib import admin
from django.urls import path, include
from oauth2_provider.views import TokenView
from users.oauth_introspection import introspect_token

urlpatterns = [
    path("oauth/introspect/", introspect_token, name="oauth-introspect"),
    path("oauth/token/", TokenView.as_view(), name="oauth-token"),
    path("admin/", admin.site.urls),

    # Anciennes routes
    path("api/users/", include("users.urls")),

    # Nouvelles routes pour React
    path("api/auth/", include("users.urls")),
]