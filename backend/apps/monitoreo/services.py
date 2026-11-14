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
