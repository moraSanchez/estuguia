"""Favoritos y solicitudes de información desde el sitio (RF09, RF10).

- Guardar o quitar una carrera de favoritos.
- Pedir información a un instituto con convenio, con consentimiento
  expreso y revocable (Sección 6.5).
- "Mis favoritos": carreras guardadas y solicitudes, con la opción de
  revocar el consentimiento.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.catalogo.models import Carrera
from apps.interacciones import services
from apps.interacciones.models import Favorito, Lead

from .views import _destino_seguro


def _carrera_publicada(pk):
    return get_object_or_404(
        Carrera.objects.filter(estado=Carrera.Estado.PUBLICADA)
        .select_related("instituto"),
        pk=pk,
    )


def _pedir_ingreso(request, carrera):
    """Sin sesión: al login, volviendo a la ficha."""
    messages.info(
        request, "Ingresá o creá tu cuenta para guardar carreras y pedir "
        "información."
    )
    return redirect_to_login(
        reverse("web:ficha_carrera", args=[carrera.pk]),
        reverse("web:ingresar"),
    )


@require_POST
def alternar_favorito(request, pk):
    carrera = _carrera_publicada(pk)
    if not request.user.is_authenticated:
        return _pedir_ingreso(request, carrera)
    guardada = services.alternar_favorito(request.user, carrera)
    if guardada:
        messages.success(request, f"Guardaste «{carrera.nombre}».")
    else:
        messages.success(
            request, f"Quitaste «{carrera.nombre}» de tus favoritos."
        )
    return redirect(_destino_seguro(
        request, reverse("web:ficha_carrera", args=[carrera.pk])
    ))


@require_POST
def solicitar_informacion(request, pk):
    carrera = _carrera_publicada(pk)
    if not request.user.is_authenticated:
        return _pedir_ingreso(request, carrera)
    destino = reverse("web:ficha_carrera", args=[carrera.pk])
    try:
        lead, creado = services.solicitar_informacion(
            request.user, carrera,
            consentimiento=request.POST.get("consentimiento") == "1",
            consulta=request.POST.get("consulta", ""),
        )
    except services.SolicitudNoPermitida as error:
        messages.error(request, str(error))
        return redirect(f"{destino}#pedir-informacion")
    if lead.estado == Lead.Estado.ERROR_ENVIO:
        messages.warning(
            request,
            "Guardamos tu solicitud, pero no pudimos enviarla al instituto "
            "en este momento. La vamos a reintentar y podés ver su estado "
            "en «Mis favoritos».",
        )
    elif creado:
        messages.success(
            request,
            f"Listo: le enviamos tus datos a {carrera.instituto.nombre} "
            "para que te contacte. Vas a ver su respuesta en «Mis "
            "consultas» y podés revocar el permiso desde «Mis favoritos».",
        )
    else:
        messages.info(
            request, "Ya pediste información sobre esta carrera."
        )
    return redirect(f"{destino}#pedir-informacion")


@login_required
def mis_favoritos(request):
    favoritos = (
        Favorito.objects.filter(usuario=request.user)
        .select_related("carrera__instituto", "carrera__area")
        .order_by("-fecha")
    )
    solicitudes = (
        Lead.objects.filter(usuario=request.user)
        .select_related("carrera__instituto")
        .order_by("-consentimiento_en")
    )
    return render(
        request,
        "web/cuenta/mis_favoritos.html",
        {"favoritos": favoritos, "solicitudes": solicitudes},
    )


@login_required
@require_POST
def revocar_solicitud(request, pk):
    lead = get_object_or_404(Lead, pk=pk, usuario=request.user)
    if services.revocar_consentimiento(lead):
        messages.success(
            request,
            "Revocaste el permiso: no vamos a compartir más tus datos con "
            "el instituto por esta solicitud y, si ya se los habíamos "
            "enviado, le pedimos que deje de usarlos.",
        )
    else:
        messages.info(request, "Ese permiso ya estaba revocado.")
    return redirect("web:mis_favoritos")
