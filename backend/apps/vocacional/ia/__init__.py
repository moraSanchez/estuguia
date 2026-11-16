"""Capa de abstracción de la IA del test vocacional (RNF14).

El resto del proyecto solo usa ``generar_devolucion``: cambiar de proveedor
es agregar un módulo y elegirlo con ``IA_PROVEEDOR``.
"""
import logging

from django.conf import settings

from .contexto import Contexto, Preferencias  # noqa: F401
from .devolucion import Devolucion  # noqa: F401
from .respaldo import devolucion_respaldo

logger = logging.getLogger(__name__)

MOTIVO_LIMITE = "limite"
MOTIVO_ERROR = "error"
MOTIVO_SIN_IA = "sin_ia"


def generar_devolucion(contexto, *, usar_ia=True, motivo_sin_ia=""):
    """Devolución personalizada; si la IA no está disponible, de respaldo.

    Nunca lanza excepciones: el test tiene que funcionar siempre.
    """
    if not usar_ia:
        return devolucion_respaldo(contexto, motivo_sin_ia or MOTIVO_SIN_IA)
    if settings.IA_PROVEEDOR != "gemini" or not settings.GEMINI_API_KEY:
        return devolucion_respaldo(contexto, MOTIVO_SIN_IA)
    from . import gemini

    try:
        return gemini.generar(contexto)
    except gemini.ErrorIA as error:
        logger.warning("Devolución de respaldo: %s", error)
        return devolucion_respaldo(contexto, MOTIVO_ERROR)
