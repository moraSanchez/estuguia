"""Django Admin de la app estadisticas (lo personaliza agus).

Las cuentas de lector institucional (CU22) las crea el equipo: primero la
cuenta con el rol «Lector institucional» y después su acceso acá.
"""
from django.contrib import admin

from .models import AccesoInstitucional


@admin.register(AccesoInstitucional)
class AccesoInstitucionalAdmin(admin.ModelAdmin):
    list_display = ("usuario", "instituto", "convenio", "activo", "creado_en")
    list_filter = ("activo",)
    search_fields = ("usuario__email", "instituto__nombre")
    autocomplete_fields = ("instituto",)
    raw_id_fields = ("usuario", "convenio")
