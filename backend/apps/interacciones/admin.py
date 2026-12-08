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


ACTOR_ESTUDIANTE = "estudiante"
ACTOR_INSTITUTO = "instituto"
ACTOR_SISTEMA = "sistema"


def _evento(fecha, actor, accion, detalles=(), tipo="neutro"):
    return {
        "fecha": fecha,
        "actor": actor,
        "accion": accion,
        "detalles": list(detalles),
        "tipo": tipo,
    }


def _lectura(mensaje):
    if mensaje.leido_en:
        leido = timezone.localtime(mensaje.leido_en)
        return f"Leído el {leido:%d/%m/%Y %H:%M}"
    return "No leído"


def historial_actividad(lead, mensajes):
    """Línea de tiempo del lead con metadatos, sin el texto de los mensajes.

    Minimización de datos (Ley 25.326): el equipo audita que hubo
    contacto, quién lo hizo, cuándo y si se leyó, pero no lee la
    conversación privada entre la persona y el instituto.
    """
    eventos = [_evento(
        lead.consentimiento_en, ACTOR_ESTUDIANTE,
        "Solicitud de información con consentimiento",
        ["Autorizó compartir nombre y correo"], "ok",
    )]
    respuestas_instituto = 0
    for indice, mensaje in enumerate(mensajes):
        largo = f"{len(mensaje.cuerpo)} caracteres"
        if mensaje.remitente_tipo == MensajeLead.Remitente.ESTUDIANTE:
            accion = (
                "Consulta inicial enviada" if indice == 0
                else "Réplica enviada por el estudiante"
            )
            actor = ACTOR_ESTUDIANTE
        else:
            respuestas_instituto += 1
            accion = (
                "Respuesta enviada por el instituto"
                if respuestas_instituto == 1
                else "Nueva respuesta del instituto"
            )
            actor = ACTOR_INSTITUTO
        eventos.append(_evento(
            mensaje.creado_en, actor, accion, [largo, _lectura(mensaje)],
            "mensaje",
        ))
    if lead.visto_en:
        eventos.append(_evento(
            lead.visto_en, ACTOR_INSTITUTO,
            "Consulta vista por el instituto", ["Primera apertura"], "ok",
        ))
    if lead.cerrado_en:
        eventos.append(_evento(
            lead.cerrado_en, ACTOR_ESTUDIANTE, "Consulta cerrada",
            ["No admite mensajes nuevos"], "neutro",
        ))
    if lead.revocado_en:
        eventos.append(_evento(
            lead.revocado_en, ACTOR_ESTUDIANTE, "Consentimiento revocado",
            ["Ley 25.326: datos personales ocultos y conversación bloqueada"],
            "alerta",
        ))
    # Mismo instante: el orden en que se agregaron (estable).
    return sorted(eventos, key=lambda e: e["fecha"])


def resumen_auditoria(lead):
    """Datos del detalle de un lead para la plantilla del admin.

    No incluye el texto de los mensajes: solo metadatos.
    """
    mensajes = list(lead.mensajes.order_by("creado_en", "pk"))
    primera = next(
        (
            m for m in mensajes
            if m.remitente_tipo == MensajeLead.Remitente.INSTITUTO
        ),
        None,
    )
    ahora = timezone.now()
    revocado = lead.revocado_en is not None
    return {
        "lead": lead,
        "eventos": historial_actividad(lead, mensajes),
        "cantidad_mensajes": len(mensajes),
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
        # Revocado: no se muestran nombre ni correo de la persona.
        "anonimo": revocado,
        "url_usuario": None if revocado else _url_admin(lead.usuario),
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

    @admin.display(description="estudiante", ordering="usuario__email")
    def estudiante(self, lead):
        if lead.revocado_en:
            return "Datos ocultos (consentimiento revocado)"
        return lead.usuario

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
