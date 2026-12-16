"""Perfil con nombre visible y foto, y pie de página del sitio."""
from io import BytesIO

import pytest
from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.cuentas import avatar
from apps.cuentas.models import AvatarUsuario

pytestmark = pytest.mark.django_db


def _imagen(formato="PNG", tamanio=(600, 400), nombre="foto.png"):
    salida = BytesIO()
    Image.new("RGB", tamanio, (37, 99, 235)).save(salida, format=formato)
    return SimpleUploadedFile(
        nombre, salida.getvalue(), content_type=f"image/{formato.lower()}"
    )


def _post_perfil(client, **extra):
    return client.post(
        reverse("web:perfil"),
        {"nombre": "Luna Pérez", **extra},
    )


def _subir(client, foto):
    return client.post(reverse("web:foto_perfil_guardar"), {"foto": foto})


def test_nombre_visible_en_la_barra(client, estudiante):
    client.force_login(estudiante)
    _post_perfil(client, nombre_visible="  Lu   P ")
    estudiante.refresh_from_db()
    assert estudiante.nombre_visible == "Lu P"
    assert "Lu P" in client.get(reverse("web:inicio")).content.decode()


def test_sin_nombre_visible_usa_el_primer_nombre(client, estudiante):
    client.force_login(estudiante)
    _post_perfil(client)
    contenido = client.get(reverse("web:inicio")).content.decode()
    assert "Luna" in contenido
    assert reverse("web:foto_perfil") not in contenido  # iniciales


def test_subir_cambiar_y_quitar_foto(client, estudiante):
    client.force_login(estudiante)
    quitar = reverse("web:foto_perfil_quitar")
    assert quitar not in client.get(reverse("web:perfil")).content.decode()
    assert _subir(client, _imagen()).json() == {"ok": True}
    html = client.get(reverse("web:perfil")).content.decode()
    assert quitar in html and "Quitar foto" in html
    assert 'name="quitar_foto"' not in html
    estudiante.refresh_from_db()
    assert estudiante.avatar_version == 1

    foto = client.get(reverse("web:foto_perfil"))
    assert foto["Content-Type"] == "image/webp"
    with Image.open(BytesIO(foto.content)) as imagen:
        assert imagen.size == (256, 256)  # recortada cuadrada
    assert "?v=1" in client.get(reverse("web:inicio")).content.decode()

    _subir(client, _imagen("JPEG", nombre="otra.jpg"))
    estudiante.refresh_from_db()
    assert estudiante.avatar_version == 2

    _post_perfil(client)  # guardar los datos no toca la foto
    estudiante.refresh_from_db()
    assert estudiante.avatar_version == 2

    assert client.get(quitar).status_code == 405
    assert client.post(quitar).status_code == 200
    estudiante.refresh_from_db()
    assert estudiante.avatar_version == 0
    assert not AvatarUsuario.objects.filter(usuario=estudiante).exists()
    assert client.get(reverse("web:foto_perfil")).status_code == 404


def test_archivo_que_no_es_imagen(client, estudiante):
    client.force_login(estudiante)
    falso = SimpleUploadedFile("virus.png", b"no soy una imagen",
                               content_type="image/png")
    for foto in (falso, _imagen("BMP", nombre="foto.png")):
        respuesta = _subir(client, foto)
        assert respuesta.status_code == 400 and respuesta.json()["error"]
    estudiante.refresh_from_db()
    assert estudiante.avatar_version == 0


def test_peso_maximo(client, estudiante, monkeypatch):
    assert avatar.TAMANIO_MAXIMO == 5 * 1024 * 1024
    monkeypatch.setattr(avatar, "TAMANIO_MAXIMO", 10)
    client.force_login(estudiante)
    respuesta = _subir(client, _imagen())
    assert respuesta.json() == {
        "error": "La foto no puede pesar más de 5 MB."}


def test_foto_pide_sesion(client):
    for nombre in ("guardar", "quitar"):
        assert client.post(
            reverse(f"web:foto_perfil_{nombre}")
        ).status_code == 302


def test_la_cache_no_muestra_una_foto_anterior(client, estudiante):
    """Quitar y volver a subir repite la versión, pero no la etiqueta."""
    client.force_login(estudiante)
    ruta = reverse("web:foto_perfil")
    _subir(client, _imagen())
    primera = client.get(ruta)
    assert "no-cache" in primera["Cache-Control"]
    condicion = {"If-None-Match": primera["ETag"]}
    assert client.get(ruta, headers=condicion).status_code == 304
    client.post(reverse("web:foto_perfil_quitar"))
    _subir(client, _imagen(tamanio=(50, 50)))
    estudiante.refresh_from_db()
    assert estudiante.avatar_version == 1
    assert client.get(ruta, headers=condicion).status_code == 200


def test_foto_perfil_es_la_de_la_sesion(client, estudiante, administradora):
    client.force_login(estudiante)
    _subir(client, _imagen())
    client.force_login(administradora)
    assert client.get(reverse("web:foto_perfil")).status_code == 404
    client.logout()
    respuesta = client.get(reverse("web:foto_perfil"))
    assert respuesta.status_code == 302


def test_pie_de_pagina(client):
    contenido = client.get(reverse("web:inicio")).content.decode()
    for enlace in ["buscar", "test_vocacional", "comunidad", "terminos",
                   "privacidad"]:
        assert f'href="{reverse(f"web:{enlace}")}"' in contenido
    assert "Ley 25.326" in contenido
