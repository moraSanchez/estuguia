"""Apertura de imágenes subidas cuidando la memoria del servidor.

Una imagen ocupa unos 4 bytes por píxel al descomprimirse, sin importar
cuánto pese el archivo. Para que entre en una instancia de 512 MB:

- se rechaza por encima de ``PIXELES_MAXIMOS``, antes de descomprimir;
- las JPEG se decodifican ya reducidas (``draft``);
- quien la usa la achica antes de rotarla, para no copiarla completa;
- se procesa una por vez en cada proceso (``TURNO``).
"""
from threading import Lock

# Alcanza para las fotos de 24 MP de los celulares (5712 x 4284).
PIXELES_MAXIMOS = 25_000_000
# El decodificador de WebP usa varias copias completas de la imagen: con
# 24 MP el proceso llegaba a 467 MB.
PIXELES_MAXIMOS_WEBP = 12_500_000

# Las demás subidas esperan su turno. Vale por proceso: con más de un
# worker de gunicorn puede haber una imagen en curso en cada uno.
TURNO = Lock()


def supera_el_limite(imagen):
    maximo = (
        PIXELES_MAXIMOS_WEBP if imagen.format == "WEBP" else PIXELES_MAXIMOS
    )
    return imagen.width * imagen.height > maximo


def cargar(imagen, lado_minimo):
    """Descomprime la imagen y la devuelve en RGB o RGBA.

    Las JPEG grandes pueden volver más chicas que el original, pero con
    ambos lados de al menos ``lado_minimo``.
    """
    imagen.draft(None, (lado_minimo, lado_minimo))
    imagen.load()
    if imagen.mode in ("RGB", "RGBA"):
        return imagen
    return imagen.convert("RGBA" if imagen.mode in ("LA", "P") else "RGB")
