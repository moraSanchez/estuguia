"""Lectura del Padrón Oficial de Establecimientos Educativos.

Fuente: Ministerio de Capital Humano, Secretaría de Educación,
https://www.argentina.gob.ar/educacion/evaluacion-e-informacion-educativa/padron-oficial-de-establecimientos-educativos

El archivo oficial es un XLSX con una hoja ``padron``: tres filas de
título, una fila de grupos (Común, Especial, Adultos...) y la fila de
encabezados. Cada fila es un establecimiento identificado por su
``Cueanexo`` (CUE de 7 dígitos + anexo de 2). El Nivel Superior No
Universitario se marca con ``1`` en las columnas ``SNU`` y ``SNU - INET``
del grupo Común (``SNU - Cursos`` son cursos cortos, no carreras).

Se lee con la biblioteca estándar (sin openpyxl). También acepta CSV con
los mismos encabezados, por ejemplo exportado desde Excel.
"""
import csv
import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from .normalizacion import PARTIDOS_GBA, clave

JURISDICCION_CABA = "CIUDAD DE BUENOS AIRES"
JURISDICCION_PBA = "BUENOS AIRES"

ALCANCE_CABA_GBA = "caba-gba"
ALCANCE_CABA_PBA = "caba-pba"
ALCANCES = (ALCANCE_CABA_GBA, ALCANCE_CABA_PBA)

# Encabezado normalizado (ver normalizacion.clave) -> atributo.
COLUMNAS = {
    "JURISDICCION": "jurisdiccion",
    "SECTOR": "sector",
    "DEPARTAMENTO": "departamento",
    "LOCALIDAD": "localidad",
    "CUEANEXO": "cueanexo",
    "NOMBRE": "nombre",
    "DOMICILIO": "domicilio",
    "C P": "codigo_postal",
    "TELEFONO": "telefono",
    "MAIL": "mail",
    "SNU": "snu",
    "SNU INET": "snu_inet",
    "SNU CURSOS": "snu_cursos",
}
OBLIGATORIAS = ("jurisdiccion", "sector", "cueanexo", "nombre", "snu")

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class PadronInvalido(Exception):
    """El archivo no tiene el formato esperado del padrón."""


@dataclass(frozen=True)
class FilaPadron:
    jurisdiccion: str
    sector: str
    departamento: str
    localidad: str
    cueanexo: str
    nombre: str
    domicilio: str
    codigo_postal: str
    telefono: str
    mail: str
    snu: bool
    snu_inet: bool
    snu_cursos: bool

    @property
    def cue(self):
        return self.cueanexo[:7]

    @property
    def anexo(self):
        return self.cueanexo[7:]

    @property
    def es_caba(self):
        return clave(self.jurisdiccion) == JURISDICCION_CABA

    @property
    def es_pba(self):
        return clave(self.jurisdiccion) == JURISDICCION_PBA

    @property
    def es_gba(self):
        return self.es_pba and clave(self.departamento) in PARTIDOS_GBA

    def es_superior(self, incluir_cursos=False):
        return self.snu or self.snu_inet or (
            incluir_cursos and self.snu_cursos
        )


# ---------------------------------------------------------------------
# Lectura de filas crudas
# ---------------------------------------------------------------------
def _indice_columna(referencia):
    letras = re.match(r"[A-Z]+", referencia).group()
    numero = 0
    for letra in letras:
        numero = numero * 26 + ord(letra) - 64
    return numero - 1


def _hoja_principal(archivo_zip):
    nombres = archivo_zip.namelist()
    if "xl/worksheets/sheet1.xml" in nombres:
        return "xl/worksheets/sheet1.xml"
    hojas = sorted(
        n for n in nombres
        if n.startswith("xl/worksheets/") and n.endswith(".xml")
    )
    if not hojas:
        raise PadronInvalido("El XLSX no tiene hojas.")
    return hojas[0]


def _filas_xlsx(ruta):
    try:
        archivo_zip = zipfile.ZipFile(ruta)
    except zipfile.BadZipFile as error:
        raise PadronInvalido(f"No es un XLSX válido: {error}") from error
    with archivo_zip:
        compartidos = []
        if "xl/sharedStrings.xml" in archivo_zip.namelist():
            raiz = ET.fromstring(archivo_zip.read("xl/sharedStrings.xml"))
            compartidos = [
                "".join(t.text or "" for t in si.iter(f"{_NS}t"))
                for si in raiz.iter(f"{_NS}si")
            ]
        with archivo_zip.open(_hoja_principal(archivo_zip)) as hoja:
            for _, elemento in ET.iterparse(hoja):
                if elemento.tag != f"{_NS}row":
                    continue
                celdas = {}
                for celda in elemento.iter(f"{_NS}c"):
                    tipo = celda.get("t")
                    valor = celda.find(f"{_NS}v")
                    if tipo == "inlineStr":
                        texto = "".join(
                            t.text or "" for t in celda.iter(f"{_NS}t")
                        )
                    elif valor is None:
                        texto = ""
                    elif tipo == "s":
                        texto = compartidos[int(valor.text)]
                    else:
                        texto = valor.text or ""
                    celdas[_indice_columna(celda.get("r"))] = texto
                elemento.clear()
                if celdas:
                    yield [celdas.get(i, "") for i in range(max(celdas) + 1)]
                else:
                    yield []


def _filas_csv(ruta):
    # Se decodifica todo antes de leer, para no reintentar a mitad de
    # archivo (Excel en Windows suele guardar en cp1252).
    contenido = Path(ruta).read_bytes()
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = contenido.decode("cp1252", errors="replace")
    # csv.Sniffer falla con las filas de título (una sola columna): se
    # elige el separador más frecuente.
    delimitador = max(";,\t", key=texto[:16384].count)
    return csv.reader(io.StringIO(texto, newline=""), delimiter=delimitador)


def filas_crudas(ruta):
    ruta = Path(ruta)
    sufijo = ruta.suffix.lower()
    if sufijo in (".xlsx", ".xlsm"):
        return _filas_xlsx(ruta)
    if sufijo in (".csv", ".txt"):
        return _filas_csv(ruta)
    # El enlace oficial a veces descarga sin extensión: se detecta el ZIP.
    if zipfile.is_zipfile(ruta):
        return _filas_xlsx(ruta)
    return _filas_csv(ruta)


# ---------------------------------------------------------------------
# Interpretación
# ---------------------------------------------------------------------
def _mapear_encabezados(fila):
    indices = {}
    for i, celda in enumerate(fila):
        atributo = COLUMNAS.get(clave(celda))
        # Si un encabezado se repite, vale la primera aparición.
        if atributo and atributo not in indices:
            indices[atributo] = i
    return indices


def _normalizar_cueanexo(texto):
    digitos = re.sub(r"\D", "", texto or "")
    if texto and re.fullmatch(r"\d+\.0+", texto.strip()):
        digitos = texto.strip().split(".")[0]
    # Si Excel lo guardó como número, se pierde el 0 inicial de CABA.
    return digitos.zfill(9) if 7 < len(digitos) < 9 else digitos


def leer_padron(ruta):
    """Itera ``FilaPadron`` de todo el archivo (sin filtrar).

    Busca la fila de encabezados en las primeras 20 filas.
    """
    filas = iter(filas_crudas(ruta))
    indices = None
    for _ in range(20):
        fila = next(filas, None)
        if fila is None:
            break
        candidato = _mapear_encabezados(fila)
        if all(c in candidato for c in OBLIGATORIAS):
            indices = candidato
            break
    if indices is None:
        raise PadronInvalido(
            "No se encontró la fila de encabezados del padrón "
            "(Jurisdicción, Sector, Cueanexo, Nombre, SNU)."
        )

    def valor(fila, atributo):
        i = indices.get(atributo)
        return (fila[i] if i is not None and i < len(fila) else "").strip()

    for fila in filas:
        cueanexo = _normalizar_cueanexo(valor(fila, "cueanexo"))
        if len(cueanexo) != 9:
            continue
        yield FilaPadron(
            jurisdiccion=valor(fila, "jurisdiccion"),
            sector=valor(fila, "sector"),
            departamento=valor(fila, "departamento"),
            localidad=valor(fila, "localidad"),
            cueanexo=cueanexo,
            nombre=valor(fila, "nombre"),
            domicilio=valor(fila, "domicilio"),
            codigo_postal=valor(fila, "codigo_postal"),
            telefono=valor(fila, "telefono"),
            mail=valor(fila, "mail"),
            snu=valor(fila, "snu") == "1",
            snu_inet=valor(fila, "snu_inet") == "1",
            snu_cursos=valor(fila, "snu_cursos") == "1",
        )


def filtrar_superior(filas, alcance=ALCANCE_CABA_GBA, incluir_cursos=False):
    """Deja solo el Nivel Superior No Universitario del alcance pedido."""
    if alcance not in ALCANCES:
        raise ValueError(f"Alcance desconocido: {alcance}")
    for fila in filas:
        if not fila.es_superior(incluir_cursos):
            continue
        if fila.es_caba:
            yield fila
        elif fila.es_pba and (alcance == ALCANCE_CABA_PBA or fila.es_gba):
            yield fila
