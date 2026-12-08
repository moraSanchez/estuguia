"""Django Admin de la app interacciones (lo personaliza agus).

El detalle de un lead usa la plantilla
``admin/interacciones/lead/change_form.html``: resumen, hitos de
auditoría y el hilo en formato conversación, todo de solo lectura.
"""
from django.contrib import admin, messages
from django.db.models import Count, Max, Min, Q
from django.db.models.functions import Coalesce
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from . import services
from .models import Lead, MensajeLead


def _url_admin(obj):
    """Enlace al detalle de ``obj`` en el admin, o None si no está."""
    if obj is None:
        return None
    opciones = obj._meta
    try:
        return reverse(
            f"admin:{opciones.app_label}_{opciones.model_name}_change",
            args=[obj.pk],
        )
    except NoReverseMatch:
        return None


def resumen_auditoria(lead):
    """Datos del detalle de un lead para la plantilla del admin."""
    mensajes = list(lead.mensajes.order_by("creado_en", "pk"))
    primera = next(
        (
            m for m in mensajes
            if m.remitente_tipo == MensajeLead.Remitente.INSTITUTO
        ),
        None,
    )
    ahora = timezone.now()
    return {
        "lead": lead,
        "mensajes": mensajes,
        "cantidad_estudiante": sum(
            m.remitente_tipo == MensajeLead.Remitente.ESTUDIANTE
            for m in mensajes
        ),
        "cantidad_instituto": sum(
            m.remitente_tipo == MensajeLead.Remitente.INSTITUTO
            for m in mensajes
        ),
        "primera_respuesta": (
            _duracion(primera.creado_en - lead.consentimiento_en)
            if primera else None
        ),
        "primera_respuesta_en": primera.creado_en if primera else None,
        "token_vencido": (
            lead.token_vence_en is not None and lead.token_vence_en <= ahora
        ),
        "url_usuario": _url_admin(lead.usuario),
        "url_carrera": _url_admin(lead.carrera),
        "url_instituto": _url_admin(lead.carrera.instituto),
    }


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
    # El hilo se muestra como conversación en la plantilla propia.
    change_form_template = "admin/interacciones/lead/change_form.html"
    actions = ["reenviar"]

    def change_view(self, request, object_id, form_url="", extra_context=None):
        lead = (
            Lead.objects.select_related("usuario", "carrera__instituto")
            .filter(pk=object_id)
            .first()
            if str(object_id).isdigit() else None
        )
        if lead is not None:
            extra_context = {
                **(extra_context or {}),
                "auditoria": resumen_auditoria(lead),
            }
        return super().change_view(
            request, object_id, form_url, extra_context=extra_context
        )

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

    def has_delete_permission(self, request, obj=None):
        # Registro de auditoría: no se borra desde el admin.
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
