"""Adjuntos de las publicaciones: validación y preparación.

Como las fotos de perfil, se guardan en la base (``AdjuntoPublicacion``):
el proyecto no usa archivos ``MEDIA``. Las imágenes se reducen y pasan a
WebP, lo que además descarta sus metadatos (EXIF, ubicación).
"""
from io import BytesIO
from pathlib import Path
from typing import NamedTuple

from PIL import Image, ImageOps, UnidentifiedImageError

from django.core.exceptions import ValidationError

from apps.cuentas import imagenes

TAMANIO_MAXIMO = 10 * 1024 * 1024
LADO_MAXIMO = 1600
LARGO_NOMBRE = 120
EXTENSIONES_IMAGEN = {".jpg", ".jpeg", ".png", ".webp"}
EXTENSIONES = EXTENSIONES_IMAGEN | {".pdf"}
# MPO: las fotos JPEG con más de una toma de algunos celulares.
FORMATOS_IMAGEN = {"JPEG", "MPO", "PNG", "WEBP"}
TIPO_PDF = "application/pdf"
TIPO_IMAGEN = "image/webp"

NO_ADMITIDO = "Formato no admitido. Subí una imagen JPG, PNG o WebP, o un PDF."
MUY_PESADO = "El archivo no puede pesar más de 10 MB."


class ArchivoListo(NamedTuple):
    """Un archivo ya validado, listo para guardar."""

    nombre: str
    tipo_contenido: str
    contenido: bytes


def procesar(archivo):
    """Valida lo subido y devuelve un ``ArchivoListo``.

    No alcanza con la extensión: también se revisa el contenido.
    """
    ruta = Path(archivo.name)
    extension = ruta.suffix.lower()
    if extension not in EXTENSIONES:
        raise ValidationError(NO_ADMITIDO)
    if archivo.size > TAMANIO_MAXIMO:
        raise ValidationError(MUY_PESADO)
    base = ruta.stem[:LARGO_NOMBRE] or "archivo"
    if extension in EXTENSIONES_IMAGEN:
        with imagenes.TURNO:
            contenido = _imagen(archivo)
        return ArchivoListo(f"{base}.webp", TIPO_IMAGEN, contenido)
    contenido = archivo.read()
    if not contenido.startswith(b"%PDF-"):
        raise ValidationError("El archivo no es un PDF válido.")
    return ArchivoListo(f"{base}.pdf", TIPO_PDF, contenido)


def _imagen(archivo):
    try:
        imagen = Image.open(archivo)
        if imagen.format not in FORMATOS_IMAGEN:
            raise ValidationError(NO_ADMITIDO)
        if imagenes.supera_el_limite(imagen):
            raise ValidationError(
                "La imagen tiene dimensiones demasiado grandes."
            )
        imagen = imagenes.cargar(imagen, LADO_MAXIMO)
    except (UnidentifiedImageError, OSError, SyntaxError,
            Image.DecompressionBombError):
        raise ValidationError("El archivo no es una imagen válida.")
    imagen.thumbnail((LADO_MAXIMO, LADO_MAXIMO), Image.Resampling.LANCZOS)
    imagen = ImageOps.exif_transpose(imagen)  # respeta la orientación
    salida = BytesIO()
    imagen.save(salida, format="WEBP", quality=85, method=4)
    return salida.getvalue()
