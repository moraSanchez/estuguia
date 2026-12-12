"""Ícono de la app: favicon, ícono de iOS y manifiesto web."""
import json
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
