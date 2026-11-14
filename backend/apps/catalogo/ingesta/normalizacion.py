"""Limpieza y normalización de textos de fuentes externas."""
import re
import unicodedata

# Los 24 partidos del Gran Buenos Aires (INDEC), normalizados como en el
# padrón (mayúsculas, sin tildes). Alcance geográfico del MVP: CABA y GBA.
PARTIDOS_GBA = frozenset({
    "ALMIRANTE BROWN", "AVELLANEDA", "BERAZATEGUI", "ESTEBAN ECHEVERRIA",
    "EZEIZA", "FLORENCIO VARELA", "GENERAL SAN MARTIN", "HURLINGHAM",
    "ITUZAINGO", "JOSE C PAZ", "LA MATANZA", "LANUS", "LOMAS DE ZAMORA",
    "MALVINAS ARGENTINAS", "MERLO", "MORENO", "MORON", "QUILMES",
    "SAN FERNANDO", "SAN ISIDRO", "SAN MIGUEL", "TIGRE",
    "TRES DE FEBRERO", "VICENTE LOPEZ",
})

# Dominios de correo que no corresponden a un sitio propio del instituto.
DOMINIOS_GENERICOS = frozenset({
    "gmail.com", "gmail.com.ar", "hotmail.com", "hotmail.com.ar",
    "yahoo.com", "yahoo.com.ar", "outlook.com", "outlook.com.ar",
    "live.com", "live.com.ar", "icloud.com", "fibertel.com.ar",
    "speedy.com.ar", "arnet.com.ar", "ciudad.com.ar",
    # Dominios de los ministerios: el correo es oficial, pero el dominio
    # no es el sitio del instituto.
    "abc.gob.ar", "abc.gov.ar", "bue.edu.ar", "buenosaires.gob.ar",
    "ms.gba.gov.ar", "infd.edu.ar",
})

# Palabras que van en minúscula al pasar un nombre a formato título.
_MINUSCULAS = frozenset({
    "de", "del", "la", "las", "los", "el", "y", "e", "en", "a", "con",
    "para", "por", "al",
})
# Siglas que quedan en mayúscula.
_SIGLAS = frozenset({
    "CABA", "IFTS", "ISFD", "ISFT", "ISFDYT", "IES", "ENS", "ISP", "ESEA",
    "INET", "UBA", "UTN", "CUE", "SNU", "II", "III", "IV", "VI", "VII",
    "VIII", "IX", "XI", "XII",
})

_ESPACIOS = re.compile(r"\s+")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.UNICODE)


def sin_tildes(texto):
    """Quita tildes y diéresis (la ñ también pasa a n)."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def limpiar_espacios(texto):
    return _ESPACIOS.sub(" ", texto or "").strip()


def clave(texto):
    """Clave de comparación: mayúsculas, sin tildes ni puntuación."""
    texto = sin_tildes(limpiar_espacios(texto)).upper()
    texto = re.sub(r"[^\w ]", " ", texto)
    return limpiar_espacios(texto)


def formato_titulo(texto):
    """Convierte ``"INSTITUTO SUPERIOR DE ARTE"`` en ``"Instituto
    Superior de Arte"``, respetando siglas y números de instituto."""
    palabras = limpiar_espacios(texto).split(" ")
    resultado = []
    for i, palabra in enumerate(palabras):
        if not palabra:
            continue
        base = re.sub(r"[^\w]", "", palabra)
        if base.upper() in _SIGLAS or any(ch.isdigit() for ch in base):
            resultado.append(palabra.upper())
        elif i > 0 and palabra.lower() in _MINUSCULAS:
            resultado.append(palabra.lower())
        else:
            resultado.append(palabra[:1].upper() + palabra[1:].lower())
    return " ".join(resultado)


def normalizar_nombre(texto):
    """Corrige mayúsculas de nombres tomados de sitios web.

    ``"Tecnicatura en SEGURIDAD E HIGIENE"`` -> ``"Tecnicatura en
    Seguridad e Higiene"``. Respeta siglas conocidas y los nombres que ya
    vienen bien escritos.
    """
    texto = limpiar_espacios(texto)
    palabras = texto.split(" ")
    resultado = []
    for i, palabra in enumerate(palabras):
        base = re.sub(r"[^\w]", "", palabra)
        gritada = base.isupper() and base.isalpha()
        if i > 0 and gritada and palabra.lower() in _MINUSCULAS:
            resultado.append(palabra.lower())  # "E", "Y", "DE"...
        elif len(base) < 2 or not gritada or base in _SIGLAS:
            resultado.append(palabra)
        else:
            resultado.append(palabra[:1].upper() + palabra[1:].lower())
    return " ".join(resultado)


def extraer_emails(texto):
    """Lista de correos válidos en un campo con varios separados por / ; ,"""
    vistos = []
    for email in _EMAIL.findall(texto or ""):
        email = email.lower().strip(".")
        if email not in vistos:
            vistos.append(email)
    return vistos


def dominio_institucional(email):
    """Dominio del correo si parece propio del instituto, si no ``None``."""
    if not email or "@" not in email:
        return None
    dominio = email.rsplit("@", 1)[1].lower()
    if dominio in DOMINIOS_GENERICOS:
        return None
    return dominio


def limpiar_telefono(texto):
    """Devuelve el teléfono, o cadena vacía si no tiene dígitos útiles."""
    texto = limpiar_espacios(texto)
    digitos = re.sub(r"\D", "", texto)
    if len(digitos) < 6 or set(digitos) == {"0"}:
        return ""
    return texto[:50]
