"""Estructuras de datos del scraping (sin acceso a la base)."""
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class CarreraDetectada:
    """Carrera encontrada en una página, antes de guardarla.

    Solo se completa lo que la página dice explícitamente: nada se deduce
    ni se inventa. Lo que falte lo completa una administradora.
    """

    nombre: str
    url: str
    duracion_anios: Decimal | None = None
    # Solo si el sitio lo muestra (ej. "Técnico Superior en X" junto a la
    # "Tecnicatura Superior en X").
    titulo: str = ""


@dataclass
class ResultadoSitio:
    """Lo que un extractor obtuvo de un sitio."""

    carreras: list = field(default_factory=list)
    paginas_visitadas: list = field(default_factory=list)
    errores: list = field(default_factory=list)


@dataclass(frozen=True)
class EntradaCatalogo:
    """Fila de un catálogo oficial centralizado.

    ``carrera`` es ``None`` cuando el catálogo solo dice qué institutos
    dictan un tipo de oferta, sin nombrar carreras concretas.
    """

    instituto: str
    url_fuente: str
    categoria: str = ""
    carrera: str | None = None
    cue: str = ""
