"""Lecturas de la app monitoreo."""
from django.core.paginator import Paginator
from django.db.models import Case, Count, IntegerField, Q, Value, When

from .models import AlertaCambio, CorridaMonitoreo, MonitorFuente

# Orden de la bandeja (CU13, paso 1): alta → media → baja. La prioridad se
# guarda como texto, así que el orden alfabético no sirve.
ORDEN_PRIORIDAD = Case(
    When(prioridad=AlertaCambio.Prioridad.ALTA, then=Value(0)),
    When(prioridad=AlertaCambio.Prioridad.MEDIA, then=Value(1)),
    When(prioridad=AlertaCambio.Prioridad.BAJA, then=Value(2)),
    default=Value(3),
    output_field=IntegerField(),
)

# Primero lo que falta revisar (pendientes y errores de fuente).
ORDEN_ESTADO = Case(
    When(estado=AlertaCambio.Estado.PENDIENTE, then=Value(0)),
    When(estado=AlertaCambio.Estado.ERROR_FUENTE, then=Value(1)),
    default=Value(2),
    output_field=IntegerField(),
)


ORDEN_BANDEJA = ("orden_estado", "orden_prioridad", "-detectada_en")


def resumen_alertas():
    """Alertas abiertas (pendientes o con error) y cuántas son de prioridad
    alta, para las tarjetas del panel."""
    abiertas = Q(estado__in=(
        AlertaCambio.Estado.PENDIENTE, AlertaCambio.Estado.ERROR_FUENTE
    ))
    return AlertaCambio.objects.aggregate(
        abiertas=Count("pk", filter=abiertas),
        altas=Count(
            "pk", filter=abiertas & Q(prioridad=AlertaCambio.Prioridad.ALTA)
        ),
    )


def alertas_bandeja(queryset=None):
    """Alertas ordenadas para la bandeja de revisión.

    Orden: pendientes y errores primero; dentro de cada grupo, prioridad
    alta → media → baja; a igual prioridad, la más reciente primero.
    Anota ``orden_estado`` y ``orden_prioridad`` para poder ordenar
    columnas en el admin.
    """
    if queryset is None:
        queryset = AlertaCambio.objects.all()
    return (
        queryset.select_related("monitor__instituto", "revisada_por")
        .annotate(orden_estado=ORDEN_ESTADO, orden_prioridad=ORDEN_PRIORIDAD)
        .order_by(*ORDEN_BANDEJA)
    )


ABIERTAS = Q(estado__in=(
    AlertaCambio.Estado.PENDIENTE, AlertaCambio.Estado.ERROR_FUENTE
))

# Filtros de la bandeja del panel: clave → (etiqueta, condición).
FILTROS_ALERTAS = {
    "abiertas": ("Por revisar", ABIERTAS),
    "revisadas": ("Revisadas", Q(estado=AlertaCambio.Estado.REVISADA)),
    "descartadas": (
        "Descartadas", Q(estado=AlertaCambio.Estado.DESCARTADA)
    ),
    "todas": ("Todas", Q()),
}

FILTRO_ALERTAS_INICIAL = "abiertas"
ALERTAS_POR_PAGINA = 15

# Filtros de las fuentes, con etiquetas cortas.
ETIQUETAS_ESTADO_FUENTE = {
    MonitorFuente.Estado.ACTIVO: "Activos",
    MonitorFuente.Estado.PAUSADO: "Pausados",
    MonitorFuente.Estado.CON_ERROR: "Con error",
    MonitorFuente.Estado.EXCLUIDO: "Excluidos",
}
FUENTES_POR_PAGINA = 25

# Fuentes con error primero; después activas, pausadas y excluidas.
ORDEN_ESTADO_FUENTE = Case(
    When(estado=MonitorFuente.Estado.CON_ERROR, then=Value(0)),
    When(estado=MonitorFuente.Estado.ACTIVO, then=Value(1)),
    When(estado=MonitorFuente.Estado.PAUSADO, then=Value(2)),
    default=Value(3),
    output_field=IntegerField(),
)


def alertas_filtradas(filtro):
    _, condicion = FILTROS_ALERTAS.get(
        filtro, FILTROS_ALERTAS[FILTRO_ALERTAS_INICIAL]
    )
    return alertas_bandeja(AlertaCambio.objects.filter(condicion))


def lineas_resumen(texto):
    """Separa el extracto de una alerta en líneas ``(tipo, texto)``.

    El tipo es ``agregada``, ``quitada`` o ``nota``.
    """
    lineas = []
    for linea in (texto or "").splitlines():
        if linea.startswith("+ "):
            lineas.append(("agregada", linea[2:]))
        elif linea.startswith("− "):
            lineas.append(("quitada", linea[2:]))
        else:
            lineas.append(("nota", linea))
    return lineas


def pagina_alertas(filtro="", pagina=None):
    """Bandeja de alertas del panel (web y app), de a 15.

    Un filtro desconocido usa ``abiertas`` y una página inexistente, la
    más cercana. Cada alerta lleva su extracto separado en ``lineas``.
    """
    if filtro not in FILTROS_ALERTAS:
        filtro = FILTRO_ALERTAS_INICIAL
    alertas = Paginator(
        alertas_filtradas(filtro), ALERTAS_POR_PAGINA
    ).get_page(pagina)
    for alerta in alertas.object_list:
        alerta.lineas = lineas_resumen(alerta.resumen_diff)
    return {
        "filtro": filtro,
        "filtros": [
            (clave, etiqueta)
            for clave, (etiqueta, _) in FILTROS_ALERTAS.items()
        ],
        "pagina": alertas,
    }


def resumen_fuentes():
    """Cantidad de fuentes por estado, para las tarjetas del panel."""
    estados = MonitorFuente.Estado
    return MonitorFuente.objects.aggregate(
        total=Count("pk"),
        activas=Count("pk", filter=Q(estado=estados.ACTIVO)),
        con_error=Count("pk", filter=Q(estado=estados.CON_ERROR)),
        pausadas=Count("pk", filter=Q(estado__in=(
            estados.PAUSADO, estados.EXCLUIDO
        ))),
    )


def fuentes_monitoreo(estado=""):
    """Fuentes vigiladas con la cantidad de alertas abiertas de cada una."""
    fuentes = MonitorFuente.objects.select_related("instituto")
    if estado in MonitorFuente.Estado.values:
        fuentes = fuentes.filter(estado=estado)
    return fuentes.annotate(
        alertas_abiertas=Count(
            "alertas",
            filter=Q(alertas__estado__in=(
                AlertaCambio.Estado.PENDIENTE,
                AlertaCambio.Estado.ERROR_FUENTE,
            )),
        ),
        orden_estado=ORDEN_ESTADO_FUENTE,
    ).order_by("orden_estado", "instituto__nombre", "url")


def pagina_fuentes(estado="", pagina=None):
    """Fuentes vigiladas del panel (web y app), de a 25.

    Un estado desconocido las trae todas y una página inexistente, la
    más cercana.
    """
    if estado not in MonitorFuente.Estado.values:
        estado = ""
    return {
        "estado": estado,
        "estados": list(ETIQUETAS_ESTADO_FUENTE.items()),
        "pagina": Paginator(
            fuentes_monitoreo(estado), FUENTES_POR_PAGINA
        ).get_page(pagina),
    }


def ultima_corrida():
    return CorridaMonitoreo.objects.select_related("lanzada_por").first()
