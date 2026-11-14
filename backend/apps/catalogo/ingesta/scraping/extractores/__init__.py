"""Extractores de carreras.

Para sumar un extractor (por ejemplo, para una plataforma de sitios que
usan muchos institutos), crear una clase que herede de ``Extractor`` y
agregarla a ``EXTRACTORES`` antes del genérico: se usa el primero cuyo
``puede_procesar`` devuelva ``True``.
"""
from .base import Extractor
from .sitio_generico import ExtractorSitioGenerico

EXTRACTORES = [ExtractorSitioGenerico()]


def extractor_para(url):
    return next(e for e in EXTRACTORES if e.puede_procesar(url))


__all__ = ["EXTRACTORES", "Extractor", "extractor_para"]
