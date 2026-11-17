"""Django Admin de la app monitoreo: fuentes vigiladas y bandeja de
alertas (RF16, RF17, CU13)."""
from django import forms
from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from apps.catalogo.admin import insignia

from . import selectors, services
from .models import AlertaCambio, CorridaMonitoreo, MonitorFuente

VARIANTE_PRIORIDAD = {
    AlertaCambio.Prioridad.ALTA: "alta",
    AlertaCambio.Prioridad.MEDIA: "media",
    AlertaCambio.Prioridad.BAJA: "baja",
}


@admin.register(MonitorFuente)
class MonitorFuenteAdmin(admin.ModelAdmin):
    list_display = (
        "instituto", "url", "estado", "ultimo_chequeo",
        "fallos_consecutivos",
    )
    list_filter = ("estado",)
    search_fields = ("instituto__nombre", "url")
    autocomplete_fields = ("instituto",)
    readonly_fields = (
        "hash_ultimo", "ultimo_chequeo", "ultimo_cambio",
        "fallos_consecutivos", "ultimo_error", "texto_ultimo",
    )


@admin.register(CorridaMonitoreo)
class CorridaMonitoreoAdmin(admin.ModelAdmin):
    list_display = (
        "iniciada_en", "origen", "lanzada_por", "fuentes_revisadas",
        "cambios", "errores", "alertas_creadas",
    )
    list_filter = ("origen",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class AlertaCambioForm(forms.ModelForm):
    class Meta:
        model = AlertaCambio
        fields = ("estado", "prioridad", "motivo_descarte")

    def clean(self):
        datos = super().clean()
        if datos.get("estado") == AlertaCambio.Estado.DESCARTADA and not (
            datos.get("motivo_descarte") or ""
        ).strip():
            self.add_error(
                "motivo_descarte",
                "Indicá el motivo para descartar la alerta.",
            )
        return datos


@admin.register(AlertaCambio)
class AlertaCambioAdmin(admin.ModelAdmin):
    """Bandeja de revisión ordenada por prioridad (CU13)."""

    form = AlertaCambioForm
    list_display = (
        "detectada_en", "instituto", "prioridad_insignia", "estado",
        "resumen_corto", "revisada_por",
    )
    list_filter = ("estado", "prioridad", "monitor__instituto")
    search_fields = ("monitor__instituto__nombre", "monitor__url")
    actions = ("accion_marcar_revisadas",)
    readonly_fields = (
        "monitor", "enlace_url", "enlace_instituto", "detectada_en",
        "resumen_diff", "revisada_por",
    )
    fieldsets = (
        (
            "Cambio detectado",
            {
                "fields": (
                    "monitor", "enlace_url", "detectada_en", "resumen_diff",
                ),
            },
        ),
        (
            "Revisión",
            {
                "fields": (
                    "enlace_instituto", ("estado", "prioridad"),
                    "motivo_descarte", "revisada_por",
                ),
                "description": (
                    "Verificá el dato en la fuente oficial y actualizá la "
                    "ficha del instituto o de la carrera. Después marcá la "
                    "alerta como revisada, o descartala indicando el motivo."
                ),
            },
        ),
    )

    def get_queryset(self, request):
        # No se usa super(): aplicaría get_ordering antes de las
        # anotaciones del selector.
        return selectors.alertas_bandeja()

    def get_ordering(self, request):
        # El listado del admin ignora el order_by del queryset y usaría el
        # ordering del modelo (-detectada_en): se fuerza el de la bandeja.
        return selectors.ORDEN_BANDEJA

    def has_add_permission(self, request):
        # Las alertas las crea el monitoreo automático (CU14).
        return False

    @admin.display(description="instituto",
                   ordering="monitor__instituto__nombre")
    def instituto(self, obj):
        return obj.monitor.instituto

    @admin.display(description="prioridad", ordering="orden_prioridad")
    def prioridad_insignia(self, obj):
        return insignia(
            obj.get_prioridad_display(), VARIANTE_PRIORIDAD[obj.prioridad]
        )

    @admin.display(description="resumen")
    def resumen_corto(self, obj):
        texto = obj.resumen_diff or ""
        return texto if len(texto) <= 80 else f"{texto[:77]}..."

    @admin.display(description="URL vigilada")
    def enlace_url(self, obj):
        return format_html(
            '<a href="{0}" target="_blank" rel="noopener">{0}</a>',
            obj.monitor.url,
        )

    @admin.display(description="ficha del instituto")
    def enlace_instituto(self, obj):
        instituto = obj.monitor.instituto
        url = reverse("admin:catalogo_instituto_change", args=[instituto.pk])
        return format_html('<a href="{}">Editar {}</a>', url, instituto)

    def save_model(self, request, obj, form, change):
        cerrada = obj.estado in (
            AlertaCambio.Estado.REVISADA, AlertaCambio.Estado.DESCARTADA
        )
        if cerrada and "estado" in form.changed_data:
            obj.revisada_por = request.user
        super().save_model(request, obj, form, change)

    @admin.action(description="Marcar como revisadas",
                  permissions=("change",))
    def accion_marcar_revisadas(self, request, queryset):
        cantidad = services.marcar_alertas_revisadas(
            queryset, admin=request.user
        )
        self.message_user(
            request, f"{cantidad} alerta(s) marcada(s) como revisada(s).",
            messages.SUCCESS,
        )
