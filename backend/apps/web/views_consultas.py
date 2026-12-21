"""Hilo de consultas entre la persona y el instituto (leads).

- «Mis consultas»: la persona ve sus solicitudes, lee las respuestas y
  sigue la conversación. Solo accede a sus propios hilos.
- Enlace del instituto (/interacciones/consulta/<token>/): sin cuenta,
  con el token que recibió por correo. Muestra los datos de la persona
  solo mientras el consentimiento esté vigente.
- Bandeja del panel institucional (/panel/instituto/consultas/): solo
  el lector institucional, que ve y responde las consultas de su
  instituto sin depender del enlace. El equipo audita desde el admin.

La lógica vive en ``apps.interacciones.services``.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Max, Q
from django.db.models.functions import Coalesce
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from apps.comunidad import selectors as comunidad_selectors
from apps.comunidad.models import alias
from apps.interacciones import services
from apps.interacciones.models import Lead, MensajeLead

from .context_processors import es_lector_institucional
from .views_institucional import (
    _sin_acceso_institucional,
    acceso_panel_institucional,
    instituto_del_lector,
)


def _consultas_de(usuario):
    """Hilos de la persona, el de actividad más reciente primero."""
    return (
        Lead.objects.filter(usuario=usuario)
        .select_related("carrera__instituto")
        .annotate(
            sin_leer=Count(
                "mensajes",
                filter=Q(
                    mensajes__remitente_tipo=MensajeLead.Remitente.INSTITUTO,
                    mensajes__leido_en__isnull=True,
                ),
            ),
            cantidad_mensajes=Count("mensajes"),
            ultima_actividad=Coalesce(
                Max("mensajes__creado_en"), "consentimiento_en"
            ),
        )
        .order_by("-ultima_actividad", "-pk")
    )


# Notificaciones de la comunidad que se listan en «Mis consultas».
LIMITE_NOTIFICACIONES = 50


def _render_consultas(request, lead=None, status=200):
    # «Institutos» (las conversaciones) o «Comunidad» (las notificaciones,
    # aparte). Con un hilo abierto, siempre «Institutos».
    comunidad = lead is None and request.GET.get("seccion") == "comunidad"
    contexto = {
        "seccion_bandeja": "comunidad" if comunidad else "institutos",
        "consultas": [] if comunidad else _consultas_de(request.user),
        "lead_actual": lead,
        "largo_maximo": services.LARGO_MAXIMO_MENSAJE,
    }
    if comunidad:
        notificaciones = list(
            comunidad_selectors.notificaciones(request.user)[
                :LIMITE_NOTIFICACIONES
            ]
        )
        for notificacion in notificaciones:
            notificacion.alias_actor = alias(notificacion.actor)
        contexto["notificaciones"] = notificaciones
    if lead is not None:
        contexto.update(
            mensajes_hilo=lead.mensajes.all(),
            hilo_abierto=services.hilo_abierto(lead),
            borrador=request.POST.get("cuerpo", "")
            if request.method == "POST" else "",
        )
    return render(
        request, "web/cuenta/mis_consultas.html", contexto, status=status
    )


@login_required(login_url="web:ingresar")
def mis_consultas(request):
    if es_lector_institucional(request.user):
        # Los institutos tienen su bandeja en el panel.
        return redirect("web:panel_instituto_consultas")
    return _render_consultas(request)


@login_required(login_url="web:ingresar")
@require_http_methods(["GET", "POST"])
def mi_consulta(request, pk):
    # Solo los hilos propios: el de otra persona da 404.
    lead = get_object_or_404(
        Lead.objects.select_related("carrera__instituto"),
        pk=pk, usuario=request.user,
    )
    if request.method == "POST":
        try:
            services.enviar_mensaje_estudiante(
                lead, request.user, request.POST.get("cuerpo", "")
            )
        except services.MensajeNoPermitido as error:
            messages.error(request, str(error))
            lead.refresh_from_db()
            return _render_consultas(request, lead, status=400)
        return redirect(
            f"{reverse('web:mi_consulta', args=[lead.pk])}#ultimo-mensaje"
        )
    services.marcar_leidos_por_estudiante(lead)
    return _render_consultas(request, lead)


@login_required(login_url="web:ingresar")
@require_POST
def cerrar_consulta(request, pk):
    lead = get_object_or_404(Lead, pk=pk, usuario=request.user)
    if services.cerrar_consulta(lead, request.user):
        messages.success(request, "Cerraste la consulta.")
    else:
        messages.info(request, "Esa consulta ya estaba cerrada.")
    return redirect("web:mi_consulta", pk=lead.pk)


# «same-origin»: la URL (con el token) no sale como Referer hacia otros
# sitios, pero los POST del propio sitio mandan su Origin real. Con
# «no-referrer» el navegador manda «Origin: null» y el control CSRF de
# Django rechaza el formulario (403).
POLITICA_REFERER = "same-origin"


def _sin_cache(respuesta):
    """El enlace lleva un token: que no quede en cachés ni buscadores."""
    respuesta["Cache-Control"] = "no-store"
    respuesta["X-Robots-Tag"] = "noindex, nofollow"
    respuesta["Referrer-Policy"] = POLITICA_REFERER
    return respuesta


@require_http_methods(["GET", "POST"])
def consulta_instituto(request, token):
    lead = services.lead_por_token(token)
    if lead is None:
        raise Http404("Enlace inválido.")
    if not services.instituto_puede_ver(lead):
        # Revocado, vencido o todavía no entregado: sin datos personales.
        motivo = (
            "revocado"
            if lead.estado == Lead.Estado.REVOCADO or lead.revocado_en
            else "vencido"
        )
        return _sin_cache(render(
            request,
            "web/consulta_instituto.html",
            {"disponible": False, "motivo": motivo},
            status=410,
        ))

    status = 200
    borrador = ""
    if request.method == "POST":
        try:
            services.responder_como_instituto(
                lead, request.POST.get("cuerpo", "")
            )
        except services.MensajeNoPermitido as error:
            messages.error(request, str(error))
            borrador = request.POST.get("cuerpo", "")
            status = 400
        else:
            messages.success(
                request,
                "Enviamos tu respuesta. Le avisamos a la persona por correo.",
            )
            return redirect(
                reverse("web:consulta_instituto", args=[lead.token_acceso])
                + "#ultimo-mensaje"
            )
    else:
        lead = services.registrar_apertura_instituto(lead)

    return _sin_cache(render(
        request,
        "web/consulta_instituto.html",
        {
            "disponible": True,
            "lead": lead,
            "mensajes_hilo": lead.mensajes.all(),
            "hilo_abierto": services.hilo_abierto(lead),
            "largo_maximo": services.LARGO_MAXIMO_MENSAJE,
            "borrador": borrador,
        },
        status=status,
    ))


# ---------------------------------------------------------------------
# Bandeja del panel institucional
# ---------------------------------------------------------------------
def _render_bandeja(request, instituto, lead=None, status=200,
                    borrador=""):
    consultas = services.consultas_del_instituto(instituto)
    contexto = {
        "instituto": instituto,
        "consultas": consultas,
        # Para la barra superior: sale del listado, sin otra consulta.
        "consultas_pendientes_instituto": sum(
            services.pendiente_del_instituto(c) for c in consultas
        ),
        "lead_actual": lead,
        "largo_maximo": services.LARGO_MAXIMO_MENSAJE,
    }
    if lead is not None:
        contexto.update(
            mensajes_hilo=lead.mensajes.all(),
            hilo_abierto=services.hilo_abierto(lead),
            borrador=borrador,
        )
    return render(
        request, "web/panel_instituto_consultas.html", contexto,
        status=status,
    )


@acceso_panel_institucional
def panel_consultas(request, instituto):
    """Listado de consultas del instituto (GET)."""
    return _render_bandeja(request, instituto)


@login_required(login_url="web:ingresar")
@require_http_methods(["GET", "POST"])
def panel_consulta(request, pk):
    """Conversación de una consulta desde el panel del instituto.

    Solo para el lector institucional del instituto de la carrera: la
    consulta de otro instituto da 404. El equipo audita desde el admin.
    """
    instituto = instituto_del_lector(request.user)
    if instituto is None:
        return _sin_acceso_institucional(request)
    lead = get_object_or_404(
        Lead.objects.select_related("usuario", "carrera__instituto"),
        pk=pk, carrera__instituto=instituto,
    )
    if not services.instituto_puede_ver(lead, por_enlace=False):
        # Revocada o no entregada: sin datos personales.
        messages.info(
            request,
            "Esa consulta ya no está disponible: la persona revocó su "
            "consentimiento.",
        )
        return redirect("web:panel_instituto_consultas")

    if request.method == "POST":
        try:
            services.responder_como_instituto(
                lead, request.POST.get("cuerpo", ""), por_enlace=False
            )
        except services.MensajeNoPermitido as error:
            messages.error(request, str(error))
            lead.refresh_from_db()
            return _render_bandeja(
                request, instituto, lead, status=400,
                borrador=request.POST.get("cuerpo", ""),
            )
        messages.success(
            request,
            "Enviamos tu respuesta. Le avisamos a la persona por correo.",
        )
        return redirect(
            reverse("web:panel_instituto_consulta", args=[lead.pk])
            + "#ultimo-mensaje"
        )

    lead = services.registrar_apertura_instituto(lead, por_enlace=False)
    return _sin_cache(_render_bandeja(request, instituto, lead))
