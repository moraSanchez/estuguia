"""Escrituras de la app monitoreo: revisión de alertas (RF17, CU13).

El monitoreo solo crea alertas; nunca publica cambios. Revisar una alerta
tampoco modifica el catálogo: la administradora actualiza la ficha desde
el panel, y ese cambio queda auditado aparte.
"""
from .models import AlertaCambio

ESTADOS_ABIERTOS = (
    AlertaCambio.Estado.PENDIENTE,
    AlertaCambio.Estado.ERROR_FUENTE,
)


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
