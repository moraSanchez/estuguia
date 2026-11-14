"""Interfaz común de los catálogos oficiales centralizados."""
from abc import ABC, abstractmethod


class CatalogoOficial(ABC):
    #: Código para la línea de comandos (``--catalogo``).
    codigo = ""
    #: Descripción para el listado de catálogos.
    descripcion = ""
    #: URL oficial que se lee (queda como fuente).
    url = ""

    @abstractmethod
    def extraer(self, cliente):
        """Devuelve una lista de ``EntradaCatalogo``.

        Toda descarga pasa por ``cliente`` (``ClienteEtico``).
        """
