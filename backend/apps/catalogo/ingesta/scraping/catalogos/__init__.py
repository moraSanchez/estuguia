"""Adaptadores de catálogos oficiales centralizados de educación superior.

Estado relevado (noviembre de 2026):

- CABA: la página oficial de profesorados (buenosaires.gob.ar) agrupa los
  institutos por tipo de profesorado, pero no nombra cada carrera. El
  adaptador ``caba-profesorados`` la lee y se usa para conciliar
  institutos (qué institutos del catálogo oficial faltan en la base).
  Las páginas de Formación Técnica Superior (IFTS) no publican un listado
  de carreras: solo convocatorias docentes.
- Provincia de Buenos Aires (abc.gob.ar / Dirección de Educación
  Superior): no se encontró un buscador público de carreras con una
  estructura estable. Los institutos de formación docente usan sitios de
  la red INFoD (``*.infd.edu.ar``), cuyo robots.txt rechaza bots (403):
  el cliente ético no los raspa.

Para sumar un catálogo: heredar de ``CatalogoOficial``, implementar
``extraer`` y agregarlo a ``CATALOGOS``. Si el catálogo nombra carreras,
cada ``EntradaCatalogo`` con ``carrera`` se guarda como borrador.
"""
from .base import CatalogoOficial
from .caba_profesorados import CatalogoCabaProfesorados

CATALOGOS = {c.codigo: c for c in (CatalogoCabaProfesorados(),)}

__all__ = ["CATALOGOS", "CatalogoOficial"]
