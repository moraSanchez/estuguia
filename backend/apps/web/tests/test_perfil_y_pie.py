"""Perfil con nombre visible y foto, y pie de página del sitio."""
from io import BytesIO

import pytest
from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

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
    respuesta = _post_perfil(client, foto=_imagen())
    assert respuesta.url == reverse("web:perfil")
    estudiante.refresh_from_db()
    assert estudiante.avatar_version == 1

    foto = client.get(reverse("web:foto_perfil"))
    assert foto["Content-Type"] == "image/webp"
    with Image.open(BytesIO(foto.content)) as imagen:
        assert imagen.size == (256, 256)  # recortada cuadrada
    assert "?v=1" in client.get(reverse("web:inicio")).content.decode()

    _post_perfil(client, foto=_imagen("JPEG", nombre="otra.jpg"))
    estudiante.refresh_from_db()
    assert estudiante.avatar_version == 2

    _post_perfil(client, quitar_foto="on")
    estudiante.refresh_from_db()
    assert estudiante.avatar_version == 0
    assert not AvatarUsuario.objects.filter(usuario=estudiante).exists()
    assert client.get(reverse("web:foto_perfil")).status_code == 404


def test_archivo_que_no_es_imagen(client, estudiante):
    client.force_login(estudiante)
    falso = SimpleUploadedFile("virus.png", b"no soy una imagen",
                               content_type="image/png")
    respuesta = _post_perfil(client, foto=falso)
    assert respuesta.status_code == 400
    assert "foto" in respuesta.context["form"].errors
    estudiante.refresh_from_db()
    assert estudiante.nombre != "Luna Pérez"  # no se guardó nada
    assert estudiante.avatar_version == 0


def test_la_foto_solo_la_ve_su_duena(client, estudiante, administradora):
    client.force_login(estudiante)
    _post_perfil(client, foto=_imagen())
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
