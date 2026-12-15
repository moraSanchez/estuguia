"""Monitoreo de fuentes desde el panel del equipo (RF16, RF17, CU13).

- Bandeja de alertas con el extracto del cambio: marcar como revisada o
  descartar con motivo (mismas reglas que el admin).
- Tabla de fuentes con "Chequear ahora" (una sola URL por pedido, con
  timeout corto). La corrida completa se hace con el comando
  ``monitorear_fuentes``, fuera de la request.
"""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.comunidad import selectors as comunidad_selectors
from apps.monitoreo import selectors as monitoreo_selectors
from apps.monitoreo import services as monitoreo_services

from .views import _destino_seguro, solo_equipo


def _avisar(request, mensaje):
    nivel, texto = mensaje
    avisar = messages.success if nivel == "exito" else messages.warning
    avisar(request, texto)


def _cerrar_alerta(request, pk, accion):
    try:
        mensaje = monitoreo_services.cerrar_desde_panel(
            pk, accion, admin=request.user,
            motivo=request.POST.get("motivo", ""),
        )
    except ValidationError as error:
        messages.error(request, error.message)
        return
    _avisar(
        request, mensaje or ("aviso", monitoreo_services.ALERTA_INEXISTENTE)
    )


@solo_equipo
def panel_monitoreo(request):
    volver = reverse("web:panel_monitoreo")
    if request.method == "POST":
        accion = request.POST.get("accion", "")
        pk = request.POST.get("pk", "")
        if accion == "importar":
            _avisar(request, monitoreo_services.importar_desde_panel())
        elif not pk.isdigit():
            messages.error(request, monitoreo_services.ACCION_NO_VALIDA)
        elif accion == "chequear":
            mensaje = monitoreo_services.chequear_desde_panel(
                int(pk), admin=request.user
            )
            _avisar(
                request,
                mensaje or ("aviso", monitoreo_services.FUENTE_INEXISTENTE),
            )
        else:
            _cerrar_alerta(request, int(pk), accion)
        return redirect(_destino_seguro(request, volver))

    bandeja = monitoreo_selectors.pagina_alertas(
        request.GET.get("filtro", ""), request.GET.get("page")
    )
    fuentes = monitoreo_selectors.pagina_fuentes(
        request.GET.get("fuentes", ""), request.GET.get("pf")
    )

    resumen = monitoreo_selectors.resumen_alertas()
    return render(
        request,
        "web/panel_monitoreo.html",
        {
            "alertas_pagina": bandeja["pagina"],
            "filtro": bandeja["filtro"],
            "filtros": bandeja["filtros"],
            "fuentes": fuentes["pagina"],
            "estado_fuentes": fuentes["estado"],
            "estados_fuente": fuentes["estados"],
            "resumen_fuentes": monitoreo_selectors.resumen_fuentes(),
            "corrida": monitoreo_selectors.ultima_corrida(),
            "alertas": resumen,
            "resumen_moderacion": comunidad_selectors.resumen_moderacion(),
            "volver": request.get_full_path(),
        },
    )
