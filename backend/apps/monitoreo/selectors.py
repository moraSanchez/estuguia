"""Lecturas de la app monitoreo."""
from django.db.models import Case, Count, IntegerField, Q, Value, When

from .models import AlertaCambio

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
