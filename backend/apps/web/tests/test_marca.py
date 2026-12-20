"""Ícono de la app: favicon, ícono de iOS y manifiesto web."""
import json
import re
from pathlib import Path

import pytest

from django.conf import settings
from django.urls import reverse

pytestmark = pytest.mark.django_db
MARCA = Path(settings.BASE_DIR) / "static" / "web" / "img" / "marca"


def test_las_paginas_enlazan_los_iconos(client):
    html = client.get(reverse("web:inicio")).content.decode()
    for archivo in ("favicon.ico", "favicon.svg", "apple-touch-icon.png",
                    "manifest.json"):
        assert f"web/img/marca/{archivo}" in html
    assert 'name="theme-color"' in html
    assert "data:image/svg+xml" not in html


def test_favicon_en_la_raiz(client):
    respuesta = client.get("/favicon.ico")
    assert respuesta.status_code == 301
    assert respuesta.url.endswith("web/img/marca/favicon.ico")


def test_manifiesto_con_iconos_existentes():
    manifiesto = json.loads(
        (MARCA / "manifest.json").read_text(encoding="utf-8")
    )
    assert manifiesto["start_url"] == "/" and manifiesto["scope"] == "/"
    propositos = {icono["purpose"] for icono in manifiesto["icons"]}
    assert {"any", "maskable"} <= propositos
    for icono in manifiesto["icons"]:
        assert (MARCA / icono["src"]).is_file()
    assert (MARCA / "logo_ESTUGUIA.webp").is_file()


def test_logo_del_encabezado_es_el_isotipo(client):
    html = client.get(reverse("web:inicio")).content.decode()
    # Encabezado y pie usan el mismo parcial.
    assert html.count("web/img/marca/isotipo.svg") == 2
    assert ">EG</div>" not in html
    assert (MARCA / "isotipo.svg").is_file()


@pytest.mark.parametrize("ruta", ["web:ingresar", "web:registrarse"])
def test_pantalla_de_ingreso_usa_el_isotipo(client, ruta):
    html = client.get(reverse(ruta)).content.decode()
    # Tarjeta de ingreso + encabezado y pie.
    assert html.count("web/img/marca/isotipo.svg") == 3
    assert ">EG<" not in html
    assert "| EstuGuía</title>" in html


def test_admin_usa_el_isotipo_y_los_iconos(cliente_admin):
    html = cliente_admin.get(reverse("admin:index")).content.decode()
    assert 'class="eg-logo" src="/static/web/img/marca/isotipo.svg"' in html
    assert ">EG<" not in html
    assert "Estu<span>Guía</span>" in html
    assert "web/img/marca/favicon.svg" in html


def test_texto_de_la_marca_con_tilde(client):
    html = client.get(reverse("web:inicio")).content.decode()
    assert "<title>EstuGuía</title>" in html
    assert 'Estu<span class="text-brand-600">Guía</span>' in html
    assert "EstuGuía. Hecho en Argentina." in html
    assert "EstuGuia" not in html


@pytest.mark.parametrize("vista, titulo", [
    ("terminos", "Términos y Condiciones"),
    ("privacidad", "Política de privacidad"),
    ("recuperar_contrasena", "Recuperar contraseña"),
])
def test_titulos_con_la_marca_unificada(client, vista, titulo):
    html = client.get(reverse(f"web:{vista}")).content.decode()
    assert f"<title>{titulo} | EstuGuía</title>" in html


def test_plantillas_sin_la_marca_en_mayusculas():
    """La marca visible es «EstuGuía» (el nombre del logo no cuenta)."""
    plantillas = Path(settings.BASE_DIR, "templates").rglob("*.html")
    con_marca_vieja = [
        plantilla.name for plantilla in plantillas
        if re.search(r"(?<!logo_)(ESTUGUIA|EstuGuia)",
                     plantilla.read_text(encoding="utf-8"))
    ]
    assert con_marca_vieja == []
