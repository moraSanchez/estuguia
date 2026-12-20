"""Rutas principales de ESTUGUIA.

- /admin/   Panel de administración (Django Admin)
- /api/v1/  API REST para la app Android
- /         Sitio web (plantillas de Django)
- /favicon.ico  Ícono de la marca (lo piden los navegadores y el admin)
"""
from django.contrib import admin
from django.shortcuts import redirect
from django.templatetags.static import static
from django.urls import include, path

admin.site.site_header = "EstuGuía · Administración"
admin.site.site_title = "EstuGuía"
admin.site.index_title = "Panel de administración"


def favicon(request):
    return redirect(static("web/img/marca/favicon.ico"), permanent=True)


urlpatterns = [
    path("favicon.ico", favicon),
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.api.urls")),
    path("", include("apps.web.urls")),
]
