"""Solicitudes de información (leads) desde el panel del equipo.

Conteo y seguimiento de los leads entre estudiantes e institutos, con la
misma regla que el Django Admin: hace falta el permiso
``interacciones.view_lead`` y solo se muestran metadatos (nunca el texto
de los mensajes; si la persona revocó el consentimiento, tampoco su
nombre ni su correo). El detalle y el reenvío siguen en el admin.
"""
from django.contrib import messages
from django.shortcuts import redirect, render

from apps.comunidad import selectors as comunidad_selectors
from apps.interacciones import auditoria
from apps.monitoreo import selectors as monitoreo_selectors

from .views import solo_equipo

SIN_PERMISO = (
    "Para ver las solicitudes de información necesitás el permiso "
    "«Can view solicitud de información (lead)»."
)


@solo_equipo
def panel_solicitudes(request):
    if not auditoria.puede_ver_leads(request.user):
        messages.error(request, SIN_PERMISO)
        return redirect("web:panel")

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
