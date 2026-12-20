"""Solicitudes de información (leads) desde el panel del equipo.

Conteo y seguimiento de los leads entre estudiantes e institutos, con la
misma regla que el Django Admin: hace falta el permiso
``interacciones.view_lead`` y solo se muestran metadatos (nunca el texto
de los mensajes; si la persona revocó el consentimiento, tampoco su
nombre ni su correo). El detalle muestra la apertura, el estado de
cierre y el historial de actividad; el reenvío sigue en el admin.
"""
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.comunidad import selectors as comunidad_selectors
from apps.interacciones import auditoria
from apps.monitoreo import selectors as monitoreo_selectors

from .views import _destino_seguro, solo_equipo

SIN_PERMISO = (
    "Para ver las solicitudes de información necesitás el permiso "
    "«Can view solicitud de información (lead)»."
)


ACTORES = {
    auditoria.ACTOR_ESTUDIANTE: "Estudiante",
    auditoria.ACTOR_INSTITUTO: "Instituto",
    auditoria.ACTOR_SISTEMA: "Sistema",
}


def _sin_permiso(request):
    messages.error(request, SIN_PERMISO)
    return redirect("web:panel")


@solo_equipo
def panel_solicitudes(request):
    if not auditoria.puede_ver_leads(request.user):
        return _sin_permiso(request)

    texto = request.GET.get("q", "").strip()
    datos = auditoria.pagina_leads(
        estado=request.GET.get("estado", ""),
        texto=texto,
        orden=request.GET.get("orden", ""),
        pagina=request.GET.get("page"),
    )
    for lead in datos["pagina"]:
        lead.primera_respuesta = (
            auditoria.duracion(
                lead.primera_respuesta_en - lead.consentimiento_en
            )
            if lead.primera_respuesta_en else ""
        )
    return render(
        request,
        "web/panel_solicitudes.html",
        {
            "pagina": datos["pagina"],
            "estado": datos["estado"],
            "estados": datos["estados"],
            "orden": datos["orden"],
            "ordenes": datos["ordenes"],
            "q": texto,
            "resumen": auditoria.resumen_leads(),
            "por_instituto": auditoria.leads_por_instituto(),
            "alertas": monitoreo_selectors.resumen_alertas(),
            "resumen_moderacion": comunidad_selectors.resumen_moderacion(),
        },
    )


@solo_equipo
def panel_solicitud(request, pk):
    """Detalle de un lead: apertura, estado de cierre e historial."""
    if not auditoria.puede_ver_leads(request.user):
        return _sin_permiso(request)
    lead = auditoria.lead_para_auditar(pk)
    if lead is None:
        raise Http404("No existe esa solicitud.")
    datos = auditoria.resumen_auditoria(lead)
    for evento in datos["eventos"]:
        evento["actor_nombre"] = ACTORES.get(evento["actor"], "")
    return render(
        request,
        "web/panel_solicitud.html",
        {
            **datos,
            "volver": _destino_seguro(
                request, reverse("web:panel_solicitudes")
            ),
            "alertas": monitoreo_selectors.resumen_alertas(),
            "resumen_moderacion": comunidad_selectors.resumen_moderacion(),
        },
    )
