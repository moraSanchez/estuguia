"""Django Admin de la app interacciones (lo personaliza agus)."""
from django.contrib import admin, messages
from django.db.models import Count, Max, Min, Q
from django.db.models.functions import Coalesce

from . import services
from .models import Lead, MensajeLead


class MensajeLeadInline(admin.TabularInline):
    """Hilo de la consulta, solo lectura para auditoría."""

    model = MensajeLead
    extra = 0
    can_delete = False
    fields = ("creado_en", "remitente_tipo", "cuerpo", "leido_en")
    readonly_fields = fields
    ordering = ("creado_en", "pk")

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def _duracion(delta):
    """«3 h 20 min», «2 d 4 h»: legible en el listado."""
    minutos = int(delta.total_seconds() // 60)
    dias, minutos = divmod(minutos, 60 * 24)
    horas, minutos = divmod(minutos, 60)
    if dias:
        return f"{dias} d {horas} h"
    if horas:
        return f"{horas} h {minutos} min"
    return f"{minutos} min"


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    """Solicitudes de información: solo lectura, con reenvío (CU08, 5a).

    Los leads los generan los estudiantes con su consentimiento; el equipo
    no los crea ni los edita. Cada uno muestra su hilo de mensajes con el
    instituto para auditar el acercamiento.
    """

    list_display = (
        "id", "usuario", "instituto", "carrera", "estado",
        "cantidad_mensajes", "ultima_actividad", "primera_respuesta",
    )
    list_filter = ("estado",)
    search_fields = (
        "carrera__nombre", "carrera__instituto__nombre", "usuario__email",
    )
    list_select_related = ("usuario", "carrera__instituto")
    readonly_fields = (
        "usuario", "carrera", "consentimiento_en", "revocado_en", "estado",
        "visto_en", "cerrado_en", "token_vence_en",
    )
    inlines = [MensajeLeadInline]
    actions = ["reenviar"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _cantidad_mensajes=Count("mensajes"),
            _ultima_actividad=Coalesce(
                Max("mensajes__creado_en"), "consentimiento_en"
            ),
            _primera_respuesta=Min(
                "mensajes__creado_en",
                filter=Q(
                    mensajes__remitente_tipo=MensajeLead.Remitente.INSTITUTO
                ),
            ),
        )

    @admin.display(description="instituto")
    def instituto(self, lead):
        return lead.carrera.instituto

    @admin.display(description="mensajes", ordering="_cantidad_mensajes")
    def cantidad_mensajes(self, lead):
        return lead._cantidad_mensajes

    @admin.display(
        description="última actividad", ordering="_ultima_actividad"
    )
    def ultima_actividad(self, lead):
        return lead._ultima_actividad

    @admin.display(
        description="1.ª respuesta del instituto",
        ordering="_primera_respuesta",
    )
    def primera_respuesta(self, lead):
        if lead._primera_respuesta is None:
            return "—"
        return _duracion(lead._primera_respuesta - lead.consentimiento_en)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.action(description="Reenviar las solicitudes seleccionadas")
    def reenviar(self, request, queryset):
        enviados = sum(
            services.enviar_lead(lead)
            for lead in queryset.filter(estado__in=services.ESTADOS_A_ENVIAR)
        )
        self.message_user(
            request,
            f"Se enviaron {enviados} solicitud(es). Las enviadas o "
            "revocadas no se reenvían.",
            messages.SUCCESS if enviados else messages.WARNING,
        )
