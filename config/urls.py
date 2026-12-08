from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny

from config.health import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path(
        "v1/schema/",
        SpectacularAPIView.as_view(authentication_classes=[], permission_classes=[AllowAny]),
        name="api-schema",
    ),
    path(
        "v1/docs/",
        SpectacularSwaggerView.as_view(
            url_name="api-schema", authentication_classes=[], permission_classes=[AllowAny]
        ),
        name="api-docs",
    ),
    path("v1/", include("apps.applications.api.urls")),
    path("v1/", include("apps.authentication.api.urls")),
    path("v1/", include("apps.tokens.api.urls")),
    path("v1/", include("apps.authorization.api.urls")),
    path("v1/", include("apps.tenants.api.urls")),
]
