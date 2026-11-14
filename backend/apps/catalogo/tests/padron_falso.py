"""Genera archivos con la estructura del padrón oficial para las pruebas."""
import csv
import zipfile
from xml.sax.saxutils import escape

TITULOS = [
    ["Listado de establecimientos educativos y sus ofertas activas."],
    ["Fuente: Padrón Oficial de Establecimientos Educativos"],
    ["Fecha de actualización: 07/09/2026."],
    ["Establecimiento - Localización", "", "", "", "", "", "", "", "",
     "", "", "", "", "Modalidad", "", "", "Común"],
]
ENCABEZADOS = [
    "Jurisdicción", "Sector", "Ámbito", "Departamento",
    "Código de departamento", "Localidad", "Código de localidad",
    "Cueanexo", "Nombre", "Domicilio", "C. P.", "Teléfono", "Mail",
    "Común", "Especial", "Adultos", "Nivel inicial - Jardín maternal",
    "Nivel inicial - Jardín de infantes", "Primario", "Secundario",
    "Secundario - INET", "SNU", "SNU - INET", "SNU - Cursos",
    # Encabezados repetidos de otros grupos, como en el archivo real.
    "Primario", "Secundario",
]


def fila(jurisdiccion, sector, departamento, localidad, cueanexo, nombre,
         domicilio="CALLE FALSA 123", telefono="011 4444-5555", mail="",
         snu="1", snu_inet="", snu_cursos="", secundario=""):
    return [
        jurisdiccion, sector, "Urbano", departamento, "00000", localidad,
        "00000000", cueanexo, nombre, domicilio, "C1000", telefono, mail,
        "1", "", "", "", "", "", secundario, "", snu, snu_inet, snu_cursos,
        "", "",
    ]


FILAS_EJEMPLO = [
    fila("Ciudad de Buenos Aires", "Privado", "Comuna 13",
         "CIUDAD DE BUENOS AIRES", "020002600",
         "CENTRO DE ESTUDIOS PARA LA COMUNICACION",
         domicilio="CAP. GRAL. RAMON FREIRE 1658 BELGRANO",
         mail="info@ceiac.edu.ar"),
    # Segundo anexo del mismo CUE (otra sede).
    fila("Ciudad de Buenos Aires", "Privado", "Comuna 1",
         "CIUDAD DE BUENOS AIRES", "020002601",
         "CENTRO DE ESTUDIOS PARA LA COMUNICACION - ANEXO",
         domicilio="AV. DE MAYO 700", mail="anexo@gmail.com"),
    fila("Buenos Aires", "Estatal", "LA MATANZA", "SAN JUSTO",
         "060123400", "INSTITUTO SUPERIOR DE FORMACION DOCENTE N 45",
         mail="isfd45@abc.gob.ar", telefono="0 0", snu="", snu_inet="1"),
    # Localidad desconocida: se usa el partido.
    fila("Buenos Aires", "Estatal", "EZEIZA", "DESCONOCIDO",
         "069000500", "ESCUELA PENITENCIARIA DE LA NACION"),
    # Interior de la provincia: solo entra con alcance caba-pba.
    fila("Buenos Aires", "Estatal", "BAHIA BLANCA", "BAHIA BLANCA",
         "060555500", "INSTITUTO SUPERIOR DEL SUR"),
    # Solo cursos: no entra salvo con incluir_cursos.
    fila("Buenos Aires", "Privado", "MORON", "MORON", "060777700",
         "CENTRO DE CURSOS", snu="", snu_cursos="1"),
    # Secundaria: nunca entra.
    fila("Ciudad de Buenos Aires", "Estatal", "Comuna 4",
         "CIUDAD DE BUENOS AIRES", "020000200", "ESCUELA SECUNDARIA",
         snu="", secundario="1"),
    # Otra provincia: nunca entra.
    fila("Córdoba", "Estatal", "CAPITAL", "CORDOBA", "140000100",
         "INSTITUTO DE CORDOBA"),
]


def _columna(indice):
    letras = ""
    indice += 1
    while indice:
        indice, resto = divmod(indice - 1, 26)
        letras = chr(65 + resto) + letras
    return letras


def escribir_xlsx(ruta, filas=FILAS_EJEMPLO):
    """XLSX mínimo con celdas de texto en línea (sin sharedStrings)."""
    todas = TITULOS + [ENCABEZADOS] + filas
    filas_xml = []
    for n, valores in enumerate(todas, start=1):
        celdas = "".join(
            f'<c r="{_columna(i)}{n}" t="inlineStr"><is><t>'
            f"{escape(v)}</t></is></c>"
            for i, v in enumerate(valores) if v != ""
        )
        filas_xml.append(f'<row r="{n}">{celdas}</row>')
    hoja = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/'
        'spreadsheetml/2006/main"><sheetData>'
        + "".join(filas_xml) + "</sheetData></worksheet>"
    )
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("xl/worksheets/sheet1.xml", hoja)
    return ruta


def escribir_csv(ruta, filas=FILAS_EJEMPLO, delimitador=";"):
    with open(ruta, "w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.writer(archivo, delimiter=delimitador)
        for valores in TITULOS + [ENCABEZADOS] + filas:
            escritor.writerow(valores)
    return ruta
