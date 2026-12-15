"""Rutas de la API REST v1 (las completa mora)."""
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from django.urls import include, path

app_name = "api"

urlpatterns = [
    path("auth/", include("apps.api.autenticacion.urls")),
    path("perfil/", include("apps.api.perfil.urls")),
    path("catalogo/", include("apps.api.catalogo.urls")),
    path("cuenta/", include("apps.api.cuenta.urls")),
    path("test/", include("apps.api.vocacional.urls")),
    path("comunidad/", include("apps.api.comunidad.urls")),
    path("admin/", include("apps.api.administracion.urls")),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "docs/",
        SpectacularSwaggerView.as_view(url_name="api:schema"),
        name="docs",
    ),
]
