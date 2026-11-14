"""Extractor genérico para sitios web de institutos terciarios.

Estrategia (requests + BeautifulSoup; Playwright opcional):

1. Descarga la página de inicio del instituto.
2. Sigue los enlaces internos que parecen de oferta académica (carreras,
   oferta, tecnicaturas, profesorados...), hasta ``max_paginas``.
3. En cada página busca textos cortos que empiezan como el nombre de una
   carrera terciaria: "Tecnicatura Superior en...", "Profesorado de...",
   "Técnico/a Superior en...", "Traductorado...".
4. Si el mismo texto dice la duración ("3 años"), la toma. No deduce el
   título ni el área: eso lo completa la administradora.
"""
import difflib
import re
from dataclasses import replace
from decimal import Decimal
from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup

from ...normalizacion import clave, limpiar_espacios, normalizar_nombre
from ..cliente import ErrorDeAcceso
from ..modelos import CarreraDetectada, ResultadoSitio
from .base import Extractor

PATRON_CARRERA = re.compile(
    r"^(?:tecnicatura|t[eé]cnic[oa](?:/a)?|profesorado|traductorado|"
    r"int[eé]rprete|enfermer[ií]a\s+profesional)"
    r"(?:\s+(?:superior|universitari[oa]|profesional))?"
    r"\s+(?:en|de|del|para|de\s+la|de\s+las|de\s+los)\s+\S",
    re.IGNORECASE,
)
# Lo que viene después de estos separadores no es parte del nombre.
SEPARADORES = re.compile(r"\s*(?::|\||–|—| - |\(|\.\s|·|»|\bplan de\b)",
                         re.IGNORECASE)
PATRON_DURACION = re.compile(
    r"(\d(?:[.,]5)?)\s*(?:años|anios|year)", re.IGNORECASE
)
PALABRAS_ENLACE = (
    "carrera", "oferta", "tecnicatura", "profesorado", "formacion",
    "estudi", "propuesta", "academic", "nivel-superior", "traductorado",
)
EXTENSIONES_IGNORADAS = (
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".jpg", ".jpeg", ".png",
    ".gif", ".zip", ".rar", ".mp4", ".mp3",
)
ETIQUETAS_CANDIDATAS = (
    "a", "li", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "b", "td",
    "th", "p", "span", "option", "dt", "summary", "button",
)
MAX_PALABRAS = 20
MIN_CARACTERES = 15
MAX_CARACTERES = 160


def _mismo_sitio(url, base):
    host = urlsplit(url).netloc.lower().removeprefix("www.")
    return host == urlsplit(base).netloc.lower().removeprefix("www.")


def nombre_de_carrera(texto):
    """Devuelve el nombre de carrera contenido en ``texto`` o ``None``."""
    texto = limpiar_espacios(texto)
    if not texto or len(texto) > 400 or not PATRON_CARRERA.match(texto):
        return None
    nombre = SEPARADORES.split(texto, maxsplit=1)[0].strip(" ,;-.")
    if not (MIN_CARACTERES <= len(nombre) <= MAX_CARACTERES):
        return None
    if len(nombre.split()) > MAX_PALABRAS:
        return None
    return normalizar_nombre(nombre)


PATRON_TITULO = re.compile(r"^t[eé]cnic[oa](?:/a)?\s+", re.IGNORECASE)
PATRON_TECNICATURA = re.compile(r"^tecnicatura\s+", re.IGNORECASE)


SIMILITUD_TITULO = 0.92


def _resto(nombre, patron):
    """Clave de lo que sigue a "Técnico/a" o "Tecnicatura", sin la palabra
    "Superior" (muchos sitios la usan en el título y no en la carrera)."""
    resto = clave(patron.sub("", nombre, count=1))
    return resto.removeprefix("SUPERIOR ")


def _parecidos(a, b):
    # Tolera erratas del sitio ("Adminstración" / "Administración").
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= (
        SIMILITUD_TITULO
    )


def unir_titulos(carreras):
    """Si el sitio muestra "Tecnicatura (Superior) en X" y "Técnico
    Superior en X", el segundo es el título del primero, no otra carrera."""
    tecnicaturas = [c for c in carreras if PATRON_TECNICATURA.match(c.nombre)]
    restos = [_resto(c.nombre, PATRON_TECNICATURA) for c in tecnicaturas]
    actualizadas = {}
    resultado = []
    for carrera in carreras:
        if PATRON_TITULO.match(carrera.nombre):
            resto = _resto(carrera.nombre, PATRON_TITULO)
            indice = next(
                (i for i, r in enumerate(restos) if _parecidos(resto, r)),
                None,
            )
            if indice is not None:
                base = actualizadas.get(indice, tecnicaturas[indice])
                actualizadas[indice] = replace(
                    base,
                    titulo=base.titulo or carrera.nombre,
                    duracion_anios=(base.duracion_anios
                                    or carrera.duracion_anios),
                )
                continue
        resultado.append(carrera)
    reemplazos = {
        id(tecnicaturas[i]): nueva for i, nueva in actualizadas.items()
    }
    return [reemplazos.get(id(c), c) for c in resultado]


def duracion_en(texto):
    coincidencia = PATRON_DURACION.search(texto or "")
    if not coincidencia:
        return None
    valor = Decimal(coincidencia.group(1).replace(",", "."))
    return valor if Decimal(1) <= valor <= Decimal(6) else None


def carreras_en_html(html, url):
    """Carreras encontradas en un HTML (sin repetir)."""
    sopa = BeautifulSoup(html, "html.parser")
    for etiqueta in sopa(["script", "style", "noscript", "template"]):
        etiqueta.decompose()
    encontradas = {}
    for elemento in sopa.find_all(ETIQUETAS_CANDIDATAS):
        texto = elemento.get_text(" ", strip=True)
        nombre = nombre_de_carrera(texto)
        if nombre is None:
            continue
        llave = clave(nombre)
        duracion = duracion_en(texto)
        previa = encontradas.get(llave)
        if previa is None or (previa.duracion_anios is None and duracion):
            encontradas[llave] = CarreraDetectada(
                nombre=nombre, url=url, duracion_anios=duracion
            )
    return list(encontradas.values())


def enlaces_de_oferta(html, url_pagina, url_sitio):
    """Enlaces internos que parecen llevar a la oferta académica."""
    sopa = BeautifulSoup(html, "html.parser")
    enlaces = []
    for a in sopa.find_all("a", href=True):
        destino = urldefrag(urljoin(url_pagina, a["href"]))[0]
        if urlsplit(destino).scheme not in ("http", "https"):
            continue
        if not _mismo_sitio(destino, url_sitio):
            continue
        if urlsplit(destino).path.lower().endswith(EXTENSIONES_IGNORADAS):
            continue
        referencia = clave(f"{a.get_text(' ', strip=True)} {destino}")
        referencia = referencia.lower().replace(" ", "-")
        if any(p in referencia for p in PALABRAS_ENLACE):
            enlaces.append(destino)
    return list(dict.fromkeys(enlaces))


class ExtractorSitioGenerico(Extractor):
    nombre = "sitio-generico"

    def extraer(self, cliente, url_sitio, *, max_paginas=8,
                renderizar=False):
        resultado = ResultadoSitio()
        pendientes = [url_sitio]
        vistas = set()
        carreras = {}
        while pendientes and len(resultado.paginas_visitadas) < max_paginas:
            url = pendientes.pop(0)
            if url in vistas:
                continue
            vistas.add(url)
            try:
                pagina = cliente.obtener(url, renderizar=renderizar)
            except ErrorDeAcceso as error:
                resultado.errores.append(str(error))
                continue
            resultado.paginas_visitadas.append(pagina.url)
            for carrera in carreras_en_html(pagina.html, pagina.url):
                llave = clave(carrera.nombre)
                previa = carreras.get(llave)
                if previa is None or (
                    previa.duracion_anios is None and carrera.duracion_anios
                ):
                    carreras[llave] = carrera
            for enlace in enlaces_de_oferta(pagina.html, pagina.url,
                                            url_sitio):
                if enlace not in vistas and enlace not in pendientes:
                    pendientes.append(enlace)
        resultado.carreras = unir_titulos(list(carreras.values()))
        return resultado
