"""Catálogo oficial de profesorados de la Ciudad de Buenos Aires.

La página agrupa los institutos en listas precedidas por frases como:
"Las instituciones que dictan los <strong>Profesorados de Lenguas
Extranjeras</strong> son:" seguidas de un ``<ul>`` con un ``<li>`` por
instituto. No nombra la carrera exacta de cada instituto, así que cada
entrada sale con ``carrera=None`` y la categoría del grupo.
"""
import re

from bs4 import BeautifulSoup

from ...normalizacion import limpiar_espacios
from ..modelos import EntradaCatalogo
from .base import CatalogoOficial

INTRO = re.compile(r"instituciones\s+que\s+dictan", re.IGNORECASE)


def entradas_en_html(html, url):
    sopa = BeautifulSoup(html, "html.parser")
    entradas = []
    for intro in sopa.find_all(string=INTRO):
        contenedor = intro.find_parent(["p", "div", "h2", "h3", "h4", "li"])
        if contenedor is None:
            continue
        destacado = contenedor.find(["strong", "b"])
        categoria = limpiar_espacios(
            destacado.get_text(" ", strip=True) if destacado
            else contenedor.get_text(" ", strip=True)
        )
        lista = contenedor.find_next_sibling(["ul", "ol"])
        if lista is None:
            continue
        for item in lista.find_all("li", recursive=False):
            nombre = limpiar_espacios(item.get_text(" ", strip=True))
            if nombre:
                entradas.append(EntradaCatalogo(
                    instituto=nombre, url_fuente=url, categoria=categoria,
                ))
    return entradas


class CatalogoCabaProfesorados(CatalogoOficial):
    codigo = "caba-profesorados"
    descripcion = (
        "CABA · Profesorados y formación en educación (buenosaires.gob.ar). "
        "Lista institutos por tipo de profesorado, sin carreras exactas."
    )
    url = (
        "https://buenosaires.gob.ar/gcaba_historico/educacion/estudiantes/"
        "sistema-educativo/profesorados-y-formacion-en-educacion"
    )

    def extraer(self, cliente):
        pagina = cliente.obtener(self.url)
        return entradas_en_html(pagina.html, pagina.url)
