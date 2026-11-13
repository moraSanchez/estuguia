"""Rutas principales de ESTUGUIA.

- /admin/   Panel de administración (Django Admin)
- /api/v1/  API REST para la app Android
- /         Sitio web (plantillas de Django)
"""
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "ESTUGUIA · Administración"
admin.site.site_title = "ESTUGUIA"
admin.site.index_title = "Panel de administración"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.api.urls")),
    path("", include("apps.web.urls")),
]
