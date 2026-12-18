"""Foto de perfil: validación, recorte cuadrado y compresión.

La imagen se guarda ya procesada (WebP de 256 x 256, normalmente menos de
30 KB) en ``AvatarUsuario``. Se descartan los metadatos (EXIF, ubicación).
"""
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from . import imagenes
from .models import AvatarUsuario, Usuario

TAMANIO_MAXIMO = 5 * 1024 * 1024  # 5 MB al subir
LADO = 256
FORMATOS_ACEPTADOS = {"JPEG", "PNG", "WEBP", "GIF"}


def procesar_imagen(archivo):
    """Devuelve los bytes WebP de la imagen recortada al centro.

    Lanza ``ValidationError`` si el archivo no es una imagen aceptada.
    """
    if archivo.size > TAMANIO_MAXIMO:
        raise ValidationError("La foto no puede pesar más de 5 MB.")
    with imagenes.TURNO:
        return _recortar(archivo)


def _recortar(archivo):
    try:
        imagen = Image.open(archivo)
        if imagen.format not in FORMATOS_ACEPTADOS:
            raise ValidationError(
                "Formato no admitido. Subí una foto JPG, PNG, WebP o GIF."
            )
        if imagenes.supera_el_limite(imagen):
            raise ValidationError(
                "La foto tiene dimensiones demasiado grandes."
            )
        # El doble del lado final, para no perder calidad al reducir.
        imagen = imagenes.cargar(imagen, LADO * 2)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValidationError("El archivo no es una imagen válida.")

    imagen = ImageOps.fit(imagen, (LADO, LADO), Image.Resampling.LANCZOS)
    imagen = ImageOps.exif_transpose(imagen)  # respeta la orientación
    salida = BytesIO()
    imagen.save(salida, format="WEBP", quality=82, method=4)
    return salida.getvalue()


def guardar_avatar(usuario, archivo):
    """Procesa y guarda la foto, y cambia la versión del usuario."""
    guardar_bytes(usuario, procesar_imagen(archivo))


def guardar_bytes(usuario, datos):
    """Guarda una foto ya procesada con ``procesar_imagen``."""
    with transaction.atomic():
        AvatarUsuario.objects.update_or_create(
            usuario=usuario,
            defaults={"imagen": datos, "tipo_contenido": "image/webp"},
        )
        _nueva_version(usuario)


def quitar_avatar(usuario):
    with transaction.atomic():
        AvatarUsuario.objects.filter(usuario=usuario).delete()
        Usuario.objects.filter(pk=usuario.pk).update(avatar_version=0)
    usuario.avatar_version = 0


def _nueva_version(usuario):
    Usuario.objects.filter(pk=usuario.pk).update(
        avatar_version=F("avatar_version") + 1
    )
    usuario.refresh_from_db(fields=["avatar_version"])
