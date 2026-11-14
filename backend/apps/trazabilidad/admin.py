"""Django Admin de la app trazabilidad: fuentes y auditoría (RF14, RF15)."""
from django.contrib import admin

from .models import Auditoria, FuenteDato


@admin.register(FuenteDato)
class FuenteDatoAdmin(admin.ModelAdmin):
    list_display = ("url_o_documento", "tipo", "fecha_obtencion")
    list_filter = ("tipo",)
    search_fields = ("url_o_documento",)
    date_hierarchy = "fecha_obtencion"


@admin.register(Auditoria)
class AuditoriaAdmin(admin.ModelAdmin):
    """Registro de solo lectura: nadie puede crear, editar ni borrar."""

    list_display = (
        "fecha", "entidad", "entidad_id", "campo",
        "valor_anterior", "valor_nuevo", "admin", "fuente",
    )
    list_filter = ("entidad", "admin")
    search_fields = ("entidad", "campo", "valor_anterior", "valor_nuevo")
    date_hierarchy = "fecha"
    list_select_related = ("admin", "fuente")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
