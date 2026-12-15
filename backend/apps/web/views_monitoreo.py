"""Monitoreo de fuentes desde el panel del equipo (RF16, RF17, CU13).

- Bandeja de alertas con el extracto del cambio: marcar como revisada o
  descartar con motivo (mismas reglas que el admin).
- Tabla de fuentes con "Chequear ahora" (una sola URL por pedido, con
  timeout corto). La corrida completa se hace con el comando
  ``monitorear_fuentes``, fuera de la request.
"""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.catalogo.ingesta.scraping.cliente import ClienteEtico
from apps.catalogo.models import Instituto
from apps.comunidad import selectors as comunidad_selectors
from apps.monitoreo import selectors as monitoreo_selectors
from apps.monitoreo import services as monitoreo_services
from apps.monitoreo import vigilancia
from apps.monitoreo.models import CorridaMonitoreo, MonitorFuente
from apps.monitoreo.vigilancia import Resultado

from .views import _destino_seguro, solo_equipo

# Etiquetas cortas para los filtros de fuentes.
ETIQUETAS_ESTADO_FUENTE = {
    MonitorFuente.Estado.ACTIVO: "Activos",
    MonitorFuente.Estado.PAUSADO: "Pausados",
    MonitorFuente.Estado.CON_ERROR: "Con error",
    MonitorFuente.Estado.EXCLUIDO: "Excluidos",
}

# "Chequear ahora" corre dentro de la request: robots.txt + la página con
# timeout de 10 s y 1 s entre ambos, por debajo del timeout del servidor.
TIMEOUT_PANEL = 10
DEMORA_PANEL = 1.0


def cliente_monitoreo():
    """Punto de extensión para las pruebas (se reemplaza por un falso)."""
    return ClienteEtico(demora=DEMORA_PANEL, timeout=TIMEOUT_PANEL)


def _chequear(request, pk):
    monitor = (
        MonitorFuente.objects.select_related("instituto")
        .exclude(estado=MonitorFuente.Estado.EXCLUIDO)
        .filter(pk=pk).first()
    )
    if monitor is None:
        messages.warning(request, "Esa fuente no existe o está excluida.")
        return
    _, totales = vigilancia.recorrer(
        [monitor], cliente_monitoreo(),
        origen=CorridaMonitoreo.Origen.PANEL, usuario=request.user,
    )
    _, chequeo = totales.chequeos[0]
    nombre = monitor.instituto.nombre
    if chequeo.tipo == Resultado.CAMBIO:
        messages.success(
            request,
            f"Se detectó un cambio en {nombre}: quedó una alerta de "
            f"prioridad {chequeo.alerta.get_prioridad_display().lower()} "
            "para revisar.",
        )
    elif chequeo.tipo == Resultado.BASE:
        messages.success(
            request, f"Primera versión de {nombre} guardada como base."
        )
    elif chequeo.tipo == Resultado.SIN_CAMBIOS:
        messages.success(request, f"{nombre}: sin cambios.")
    else:
        aviso = f"No se pudo acceder a {nombre}: {chequeo.detalle}"
        if chequeo.alerta is not None:
            aviso += " Se creó una alerta de error de fuente."
        messages.warning(request, aviso)


def _importar_sitios(request):
    """Crea las fuentes que falten desde el sitio web de los institutos."""
    creados = vigilancia.sincronizar_monitores(Instituto.objects.all())
    if creados:
        messages.success(
            request,
            f"Se agregaron {len(creados)} sitio(s) de institutos al "
            "monitoreo. Usá «Chequear ahora» para revisarlos por primera "
            "vez.",
        )
    else:
        messages.info(
            request,
            "No había sitios nuevos para importar: todos los institutos con "
            "sitio web ya están en el monitoreo.",
        )


def _cerrar_alerta(request, pk, accion):
    try:
        mensaje = monitoreo_services.cerrar_desde_panel(
            pk, accion, admin=request.user,
            motivo=request.POST.get("motivo", ""),
        )
    except ValidationError as error:
        messages.error(request, error.message)
        return
    nivel, texto = mensaje or (
        "aviso", monitoreo_services.ALERTA_INEXISTENTE
    )
    avisar = messages.success if nivel == "exito" else messages.warning
    avisar(request, texto)


@solo_equipo
def panel_monitoreo(request):
    volver = reverse("web:panel_monitoreo")
    if request.method == "POST":
        accion = request.POST.get("accion", "")
        pk = request.POST.get("pk", "")
        if accion == "importar":
            _importar_sitios(request)
        elif not pk.isdigit():
            messages.error(request, monitoreo_services.ACCION_NO_VALIDA)
        elif accion == "chequear":
            _chequear(request, int(pk))
        else:
            _cerrar_alerta(request, int(pk), accion)
        return redirect(_destino_seguro(request, volver))

    bandeja = monitoreo_selectors.pagina_alertas(
        request.GET.get("filtro", ""), request.GET.get("page")
    )

    estado_fuentes = request.GET.get("fuentes", "")
    if estado_fuentes not in MonitorFuente.Estado.values:
        estado_fuentes = ""
    fuentes = Paginator(
        monitoreo_selectors.fuentes_monitoreo(estado_fuentes), 25
    ).get_page(request.GET.get("pf"))

    resumen = monitoreo_selectors.resumen_alertas()
    return render(
        request,
        "web/panel_monitoreo.html",
        {
            "alertas_pagina": bandeja["pagina"],
            "filtro": bandeja["filtro"],
            "filtros": bandeja["filtros"],
            "fuentes": fuentes,
            "estado_fuentes": estado_fuentes,
            "estados_fuente": list(ETIQUETAS_ESTADO_FUENTE.items()),
            "resumen_fuentes": monitoreo_selectors.resumen_fuentes(),
            "corrida": monitoreo_selectors.ultima_corrida(),
            "alertas": resumen,
            "resumen_moderacion": comunidad_selectors.resumen_moderacion(),
            "volver": request.get_full_path(),
        },
    )
