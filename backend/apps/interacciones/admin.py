"""Django Admin de la app interacciones (lo personaliza agus).

El detalle de un lead usa la plantilla
``admin/interacciones/lead/change_form.html``: resumen, hitos de
auditoría y el hilo en formato conversación, todo de solo lectura.
"""
from django.contrib import admin, messages
from django.urls import NoReverseMatch, reverse

from . import auditoria, services
from .models import Lead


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


def _auditoria(lead):
    """La auditoría compartida más los enlaces propios del admin."""
    datos = auditoria.resumen_auditoria(lead)
    return {
        **datos,
        "url_usuario": (
            None if datos["anonimo"] else _url_admin(lead.usuario)
        ),
        "url_carrera": _url_admin(lead.carrera),
        "url_instituto": _url_admin(lead.carrera.instituto),
    }


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    """Solicitudes de información: solo lectura, con reenvío (CU08, 5a).

    Los leads los generan los estudiantes con su consentimiento; el equipo
    no los crea ni los edita. Cada uno muestra su hilo de mensajes con el
    instituto para auditar el acercamiento.
    """

    list_display = (
        "id", "estudiante", "instituto", "carrera", "estado",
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
    # Detalle propio: resumen, hitos e historial de actividad (sin el
    # texto de los mensajes).
    change_form_template = "admin/interacciones/lead/change_form.html"
    actions = ["reenviar"]

    def change_view(self, request, object_id, form_url="", extra_context=None):
        lead = (
            auditoria.lead_para_auditar(object_id)
            if str(object_id).isdigit() else None
        )
        if lead is not None:
            extra_context = {
                **(extra_context or {}),
                "auditoria": _auditoria(lead),
            }
        return super().change_view(
            request, object_id, form_url, extra_context=extra_context
        )

    def get_queryset(self, request):
        return auditoria.leads_con_actividad(super().get_queryset(request))

    @admin.display(description="estudiante", ordering="usuario__email")
    def estudiante(self, lead):
        if lead.revocado_en:
            return "Datos ocultos (consentimiento revocado)"
        return lead.usuario

    @admin.display(description="instituto")
    def instituto(self, lead):
        return lead.carrera.instituto

    @admin.display(description="mensajes", ordering="cantidad_mensajes")
    def cantidad_mensajes(self, lead):
        return lead.cantidad_mensajes

    @admin.display(
        description="última actividad", ordering="ultima_actividad"
    )
    def ultima_actividad(self, lead):
        return lead.ultima_actividad

    @admin.display(
        description="1.ª respuesta del instituto",
        ordering="primera_respuesta_en",
    )
    def primera_respuesta(self, lead):
        if lead.primera_respuesta_en is None:
            return "—"
        return auditoria.duracion(
            lead.primera_respuesta_en - lead.consentimiento_en
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        # Registro de auditoría: no se borra desde el admin.
        return False

    @admin.action(description="Reenviar las solicitudes seleccionadas")
    def reenviar(self, request, queryset):
        nivel, texto = services.reenviar_leads(queryset)
        self.message_user(
            request, texto,
            messages.SUCCESS if nivel == "exito" else messages.WARNING,
        )
