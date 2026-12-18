"""Fotos y adjuntos: reducción, límite de píxeles y turno (sin base)."""
from io import BytesIO

import pytest
from PIL import Image

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.comunidad import adjuntos
from apps.cuentas import avatar, imagenes


def _archivo(lados, formato="JPEG", modo="RGB", orientacion=None):
    imagen = Image.new(modo, lados)
    # Mitad izquierda blanca, para reconocer la orientación.
    blanco = {"P": 255, "L": 255}.get(modo, (255,) * len(modo))
    imagen.paste(blanco, (0, 0, lados[0] // 2, lados[1]))
    exif = Image.Exif()
    if orientacion:
        exif[0x0112] = orientacion
    salida = BytesIO()
    imagen.save(salida, formato, exif=exif)
    extension = formato.lower()
    return SimpleUploadedFile(f"foto.{extension}", salida.getvalue())


def _adjunto(archivo):
    return Image.open(BytesIO(adjuntos.procesar(archivo).contenido))


def _avatar(archivo):
    return Image.open(BytesIO(avatar.procesar_imagen(archivo)))


@pytest.mark.parametrize("formato, modo", [
    ("JPEG", "RGB"), ("JPEG", "L"), ("JPEG", "CMYK"),
    ("PNG", "RGB"), ("PNG", "RGBA"), ("PNG", "P"), ("WEBP", "RGB"),
])
def test_reduce_todos_los_formatos(formato, modo):
    lados = (4000, 3000)
    assert _adjunto(_archivo(lados, formato, modo)).size == (1600, 1200)
    assert _avatar(_archivo(lados, formato, modo)).size == (256, 256)


def test_no_agranda_las_chicas():
    assert _adjunto(_archivo((300, 200))).size == (300, 200)


@pytest.mark.parametrize("formato", ["JPEG", "PNG", "WEBP"])
def test_respeta_la_orientacion(formato):
    # Orientación 6: se gira 90° a la derecha; lo izquierdo queda arriba.
    adjunto = _adjunto(_archivo((4000, 3000), formato, orientacion=6))
    assert adjunto.size == (1200, 1600)
    foto = _avatar(_archivo((4000, 3000), formato, orientacion=6))
    for imagen in (adjunto, foto):
        gris = imagen.convert("L")
        assert gris.getpixel((gris.width // 2, 10)) > 200
        assert gris.getpixel((gris.width // 2, gris.height - 10)) < 50


@pytest.mark.parametrize("procesar", [
    avatar.procesar_imagen, adjuntos.procesar,
])
def test_rechaza_demasiados_pixeles(procesar, monkeypatch):
    monkeypatch.setattr(imagenes, "PIXELES_MAXIMOS", 100 * 100)
    procesar(_archivo((100, 100)))
    with pytest.raises(ValidationError, match="demasiado grandes"):
        procesar(_archivo((101, 100)))
    assert not imagenes.TURNO.locked()  # un error no traba las demás


def test_webp_tiene_un_limite_menor(monkeypatch):
    monkeypatch.setattr(imagenes, "PIXELES_MAXIMOS_WEBP", 50 * 50)
    adjuntos.procesar(_archivo((100, 100), "PNG"))
    with pytest.raises(ValidationError, match="demasiado grandes"):
        adjuntos.procesar(_archivo((100, 100), "WEBP"))


@pytest.mark.parametrize("modulo, procesar, interna", [
    (avatar, avatar.procesar_imagen, "_recortar"),
    (adjuntos, adjuntos.procesar, "_imagen"),
])
def test_se_procesa_una_por_vez(modulo, procesar, interna, monkeypatch):
    tomado = []
    monkeypatch.setattr(
        modulo, interna,
        lambda archivo: tomado.append(imagenes.TURNO.locked()) or b"",
    )
    procesar(_archivo((50, 50)))
    assert tomado == [True]
    assert not imagenes.TURNO.locked()
