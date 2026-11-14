"""Interfaz común de los extractores de carreras."""
from abc import ABC, abstractmethod


class Extractor(ABC):
    #: Nombre corto para los reportes.
    nombre = "extractor"

    def puede_procesar(self, url):
        """True si este extractor sabe leer el sitio de ``url``."""
        return True

    @abstractmethod
    def extraer(self, cliente, url_sitio, *, max_paginas=8,
                renderizar=False):
        """Devuelve un ``ResultadoSitio`` con las carreras del sitio.

        Toda descarga pasa por ``cliente`` (``ClienteEtico``).
        """
