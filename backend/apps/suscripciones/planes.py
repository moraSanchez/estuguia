"""Planes de la suscripción institucional (propuesta, Sección 2.5).

- Básico: gratuito. Ficha verificada con la información del convenio y
  recepción de consultas.
- Pro: panel de estadísticas, informes, comparativas anonimizadas del
  sector y exportación CSV.
- Destacado: todo lo del Pro más posicionamiento patrocinado, siempre
  identificado y sin tocar el orden de la búsqueda ni el test vocacional.

Los precios salen de la configuración (``SUSCRIPCION_PRECIO_*_ARS``):
la propuesta los define a partir de los pilotos.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from apps.catalogo.models import Convenio

Plan = Convenio.Plan


@dataclass(frozen=True)
class Beneficio:
    texto: str
    proximamente: bool = False


@dataclass(frozen=True)
class PlanInstitucional:
    codigo: str
    nombre: str
    resumen: str
    beneficios: tuple
    ajuste_precio: str = ""

    @property
    def gratuito(self):
        return self.codigo == Plan.BASICO

    @property
    def precio(self):
        """Precio mensual en ARS."""
        if self.gratuito:
            return Decimal("0")
        valor = getattr(settings, self.ajuste_precio)
        try:
            precio = Decimal(str(valor)).quantize(Decimal("0.01"))
        except InvalidOperation as error:
            raise ImproperlyConfigured(
                f"{self.ajuste_precio} tiene que ser un número."
            ) from error
        if precio <= 0:
            raise ImproperlyConfigured(
                f"{self.ajuste_precio} tiene que ser mayor que cero."
            )
        return precio


PLANES = {
    Plan.BASICO: PlanInstitucional(
        codigo=Plan.BASICO,
        nombre="Básico",
        resumen="Presencia verificada en ESTUGUIA, sin costo.",
        beneficios=(
            Beneficio(
                "Ficha verificada con la información que envía el "
                "instituto por convenio"
            ),
            Beneficio(
                "Leyenda «Información provista por la institución» con la "
                "fecha de actualización"
            ),
            Beneficio(
                "Recepción de consultas de estudiantes por correo y en "
                "el panel"
            ),
        ),
    ),
    Plan.PRO: PlanInstitucional(
        codigo=Plan.PRO,
        nombre="Pro",
        resumen="Medí el interés en tus carreras y compará con el sector.",
        ajuste_precio="SUSCRIPCION_PRECIO_PRO_ARS",
        beneficios=(
            Beneficio("Todo lo del Plan Básico"),
            Beneficio(
                "Panel completo de estadísticas: vistas, favoritos, "
                "solicitudes y conversión"
            ),
            Beneficio("Comparativas anonimizadas con el sector"),
            Beneficio("Exportación de reportes en CSV"),
            Beneficio("Informes periódicos por correo", proximamente=True),
        ),
    ),
    Plan.DESTACADO: PlanInstitucional(
        codigo=Plan.DESTACADO,
        nombre="Destacado",
        resumen="Más visibilidad, siempre identificada como patrocinada.",
        ajuste_precio="SUSCRIPCION_PRECIO_DESTACADO_ARS",
        beneficios=(
            Beneficio("Todo lo del Plan Pro"),
            Beneficio(
                "Posicionamiento patrocinado en espacios propios, con la "
                "etiqueta «Patrocinado»",
                proximamente=True,
            ),
            Beneficio(
                "No cambia el orden de la búsqueda ni los resultados del "
                "test vocacional"
            ),
        ),
    ),
}


def todos():
    return list(PLANES.values())


def obtener(codigo):
    """Plan por código, o None si no existe."""
    return PLANES.get(codigo)
