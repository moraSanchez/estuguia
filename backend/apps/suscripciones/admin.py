"""Pagos de suscripción en el admin: solo lectura, para auditoría.

Los pagos los crea el panel del instituto y los actualiza Mercado Pago
(retorno y webhook); el equipo no los edita ni los borra.
"""
import json

from django.contrib import admin
from django.utils.html import format_html

from .models import PagoSuscripcion


@admin.register(PagoSuscripcion)
class PagoSuscripcionAdmin(admin.ModelAdmin):
    list_display = (
        "creado_en", "instituto", "plan", "monto", "moneda", "estado",
        "estado_mp", "payment_id", "periodo_hasta",
    )
    list_filter = ("estado", "plan", "moneda")
    search_fields = (
        "convenio__instituto__nombre", "external_reference",
        "preference_id", "payment_id",
    )
    date_hierarchy = "creado_en"
    list_select_related = ("convenio__instituto",)
    fields = (
        "convenio", "plan", "monto", "moneda", "estado", "estado_mp",
        "detalle_mp", "external_reference", "preference_id", "payment_id",
        "usuario", "creado_en", "actualizado_en", "aprobado_en",
        "periodo_desde", "periodo_hasta", "metadatos_legibles",
    )
    readonly_fields = fields

    @admin.display(description="Instituto",
                   ordering="convenio__instituto__nombre")
    def instituto(self, obj):
        return obj.convenio.instituto

    @admin.display(description="Metadatos de auditoría")
    def metadatos_legibles(self, obj):
        return format_html(
            "<pre style='white-space:pre-wrap;margin:0'>{}</pre>",
            json.dumps(obj.metadatos, indent=2, ensure_ascii=False),
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
