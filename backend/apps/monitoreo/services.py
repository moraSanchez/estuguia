"""Escrituras de la app monitoreo: alertas y fuentes (RF16, RF17, CU13).

El monitoreo solo crea alertas; nunca publica cambios. Revisar una alerta
tampoco modifica el catálogo: la administradora actualiza la ficha desde
el panel, y ese cambio queda auditado aparte.
"""
from django.core.exceptions import ValidationError

from apps.catalogo.ingesta.scraping.cliente import ClienteEtico
from apps.catalogo.models import Instituto

from . import vigilancia
from .models import AlertaCambio, CorridaMonitoreo, MonitorFuente

ESTADOS_ABIERTOS = (
    AlertaCambio.Estado.PENDIENTE,
    AlertaCambio.Estado.ERROR_FUENTE,
)

# Textos del panel, iguales en la web y en la app.
ACCION_NO_VALIDA = "Acción de monitoreo no válida."
ALERTA_INEXISTENTE = "Esa alerta ya no existe."
ALERTA_CERRADA = "Esa alerta ya estaba cerrada."
FUENTE_INEXISTENTE = "Esa fuente no existe o está excluida."

# "Chequear ahora" corre dentro de la request: robots.txt + la página con
# timeout de 10 s y 1 s entre ambos, por debajo del timeout del servidor.
TIMEOUT_PANEL = 10
DEMORA_PANEL = 1.0


def marcar_alertas_revisadas(alertas, *, admin):
    """Marca como revisadas las alertas abiertas. Devuelve la cantidad.

    Las alertas ya revisadas o descartadas no se tocan.
    """
    ids = list(alertas.values_list("pk", flat=True))
    return AlertaCambio.objects.filter(
        pk__in=ids, estado__in=ESTADOS_ABIERTOS
    ).update(estado=AlertaCambio.Estado.REVISADA, revisada_por=admin)


def descartar_alerta(alerta, *, admin, motivo):
    """Descarta una alerta abierta con su motivo (CU13, flujo 3a).

    Lanza ``ValueError`` si falta el motivo. Devuelve ``False`` si la
    alerta ya estaba cerrada.
    """
    motivo = (motivo or "").strip()
    if not motivo:
        raise ValueError("Indicá el motivo para descartar la alerta.")
    return bool(AlertaCambio.objects.filter(
        pk=alerta.pk, estado__in=ESTADOS_ABIERTOS
    ).update(
        estado=AlertaCambio.Estado.DESCARTADA,
        motivo_descarte=motivo,
        revisada_por=admin,
    ))


def cerrar_desde_panel(pk, accion, *, admin, motivo=""):
    """Revisa o descarta una alerta desde el panel (web y app).

    Devuelve el mensaje para el equipo como ``(nivel, texto)``, con nivel
    ``exito`` o ``aviso``, o ``None`` si la alerta ya no existe. Lanza
    ``ValidationError`` si la acción no es válida o falta el motivo.
    """
    if accion not in ("revisar", "descartar"):
        raise ValidationError(ACCION_NO_VALIDA)
    alerta = AlertaCambio.objects.filter(pk=pk).first()
    if alerta is None:
        return None
    if accion == "revisar":
        cerrada = marcar_alertas_revisadas(
            AlertaCambio.objects.filter(pk=pk), admin=admin
        )
        texto = "Alerta marcada como revisada."
    else:
        try:
            cerrada = descartar_alerta(alerta, admin=admin, motivo=motivo)
        except ValueError as error:
            raise ValidationError(str(error)) from error
        texto = "Alerta descartada."
    if not cerrada:
        return "aviso", ALERTA_CERRADA
    return "exito", texto


def cliente_panel():
    """Punto de extensión para las pruebas (se reemplaza por un falso)."""
    return ClienteEtico(demora=DEMORA_PANEL, timeout=TIMEOUT_PANEL)


def chequear_desde_panel(pk, *, admin):
    """"Chequear ahora" (web y app): revisa una sola fuente en el momento.

    Devuelve el mensaje para el equipo como ``(nivel, texto)``, con nivel
    ``exito`` o ``aviso``, o ``None`` si la fuente no existe o está
    excluida. Si hubo cambios solo crea una alerta: no toca el catálogo.
    """
    monitor = (
        MonitorFuente.objects.select_related("instituto")
        .exclude(estado=MonitorFuente.Estado.EXCLUIDO)
        .filter(pk=pk).first()
    )
    if monitor is None:
        return None
    _, totales = vigilancia.recorrer(
        [monitor], cliente_panel(),
        origen=CorridaMonitoreo.Origen.PANEL, usuario=admin,
    )
    _, chequeo = totales.chequeos[0]
    nombre = monitor.instituto.nombre
    if chequeo.tipo == vigilancia.Resultado.CAMBIO:
        prioridad = chequeo.alerta.get_prioridad_display().lower()
        return "exito", (
            f"Se detectó un cambio en {nombre}: quedó una alerta de "
            f"prioridad {prioridad} para revisar."
        )
    if chequeo.tipo == vigilancia.Resultado.BASE:
        return "exito", f"Primera versión de {nombre} guardada como base."
    if chequeo.tipo == vigilancia.Resultado.SIN_CAMBIOS:
        return "exito", f"{nombre}: sin cambios."
    aviso = f"No se pudo acceder a {nombre}: {chequeo.detalle}"
    if chequeo.alerta is not None:
        aviso += " Se creó una alerta de error de fuente."
    return "aviso", aviso


def importar_desde_panel():
    """Crea las fuentes que falten desde el sitio web de los institutos.

    No consulta los sitios. Devuelve el mensaje como ``(nivel, texto)``.
    """
    creados = vigilancia.sincronizar_monitores(Instituto.objects.all())
    if creados:
        return "exito", (
            f"Se agregaron {len(creados)} sitio(s) de institutos al "
            "monitoreo. Usá «Chequear ahora» para revisarlos por primera vez."
        )
    return "exito", (
        "No había sitios nuevos para importar: todos los institutos con "
        "sitio web ya están en el monitoreo."
    )
