"""Monitoreo de fuentes desde el panel del equipo (RF16, RF17, CU13).

- Bandeja de alertas con el extracto del cambio: marcar como revisada o
  descartar con motivo (mismas reglas que el admin).
- Tabla de fuentes con "Chequear ahora" (una sola URL por pedido, con
  timeout corto). La corrida completa se hace con el comando
  ``monitorear_fuentes``, fuera de la request.
"""
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.catalogo.ingesta.scraping.cliente import ClienteEtico
from apps.catalogo.models import Instituto
from apps.comunidad import selectors as comunidad_selectors
from apps.monitoreo import selectors as monitoreo_selectors
from apps.monitoreo import services as monitoreo_services
from apps.monitoreo import vigilancia
from apps.monitoreo.models import (
    AlertaCambio,
    CorridaMonitoreo,
    MonitorFuente,
)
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


def _lineas_resumen(texto):
    """Separa el extracto en líneas marcadas como agregada/quitada."""
    lineas = []
    for linea in (texto or "").splitlines():
        if linea.startswith("+ "):
            lineas.append(("agregada", linea[2:]))
        elif linea.startswith("− "):
            lineas.append(("quitada", linea[2:]))
        else:
            lineas.append(("nota", linea))
    return lineas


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


def _revisar_alerta(request, alerta, accion):
    if accion == "revisar":
        cantidad = monitoreo_services.marcar_alertas_revisadas(
            AlertaCambio.objects.filter(pk=alerta.pk), admin=request.user
        )
        if cantidad:
            messages.success(request, "Alerta marcada como revisada.")
        else:
            messages.warning(request, "Esa alerta ya estaba cerrada.")
        return
    try:
        descartada = monitoreo_services.descartar_alerta(
            alerta, admin=request.user,
            motivo=request.POST.get("motivo", ""),
        )
    except ValueError as error:
        messages.error(request, str(error))
        return
    if descartada:
        messages.success(request, "Alerta descartada.")
    else:
        messages.warning(request, "Esa alerta ya estaba cerrada.")


@solo_equipo
def panel_monitoreo(request):
    volver = reverse("web:panel_monitoreo")
    if request.method == "POST":
        accion = request.POST.get("accion", "")
        pk = request.POST.get("pk", "")
        if accion == "importar":
            _importar_sitios(request)
        elif not pk.isdigit():
            messages.error(request, "Acción de monitoreo no válida.")
        elif accion == "chequear":
            _chequear(request, int(pk))
        elif accion in ("revisar", "descartar"):
            alerta = AlertaCambio.objects.filter(pk=int(pk)).first()
            if alerta is None:
                messages.warning(request, "Esa alerta ya no existe.")
            else:
                _revisar_alerta(request, alerta, accion)
        else:
            messages.error(request, "Acción de monitoreo no válida.")
        return redirect(_destino_seguro(request, volver))

    filtro = request.GET.get("filtro", "abiertas")
    if filtro not in monitoreo_selectors.FILTROS_ALERTAS:
        filtro = "abiertas"
    alertas = Paginator(
        monitoreo_selectors.alertas_filtradas(filtro), 15
    ).get_page(request.GET.get("page"))
    for alerta in alertas.object_list:
        alerta.lineas = _lineas_resumen(alerta.resumen_diff)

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
            "alertas_pagina": alertas,
            "filtro": filtro,
            "filtros": [
                (clave, etiqueta)
                for clave, (etiqueta, _) in
                monitoreo_selectors.FILTROS_ALERTAS.items()
            ],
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
