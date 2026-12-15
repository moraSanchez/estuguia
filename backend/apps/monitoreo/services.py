"""Escrituras de la app monitoreo: revisión de alertas (RF17, CU13).

El monitoreo solo crea alertas; nunca publica cambios. Revisar una alerta
tampoco modifica el catálogo: la administradora actualiza la ficha desde
el panel, y ese cambio queda auditado aparte.
"""
from django.core.exceptions import ValidationError

from .models import AlertaCambio

ESTADOS_ABIERTOS = (
    AlertaCambio.Estado.PENDIENTE,
    AlertaCambio.Estado.ERROR_FUENTE,
)

# Textos del panel, iguales en la web y en la app.
ACCION_NO_VALIDA = "Acción de monitoreo no válida."
ALERTA_INEXISTENTE = "Esa alerta ya no existe."
ALERTA_CERRADA = "Esa alerta ya estaba cerrada."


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
