"""Permisos de toda la API: recorre cada ruta y método (Bloque 19).

Una ruta nueva exige sesión, salvo que se la agregue a ``PUBLICAS``, y
dentro de ``admin/`` exige además ser del equipo.
"""
import re

import pytest

from django.urls import get_resolver

pytestmark = pytest.mark.django_db

BASE = "api/v1/"
METODOS = ("get", "post", "put", "patch", "delete")

# Lo que se puede usar sin cuenta, igual que en la web.
PUBLICAS = {
    ("post", "auth/registro/"),
    ("post", "auth/login/"),
    ("post", "auth/google/"),
    ("post", "auth/activacion/reenviar/"),
    ("post", "auth/token/refrescar/"),
    ("post", "auth/logout/"),
    ("post", "auth/contrasena/recuperar/"),
    ("post", "auth/contrasena/restablecer/"),
    ("get", "catalogo/inicio/"),
    ("get", "catalogo/filtros/"),
    ("get", "catalogo/tendencias/"),
    ("get", "catalogo/localidades/"),
    ("get", "catalogo/localidades/1/"),
    ("get", "catalogo/areas/"),
    ("get", "catalogo/areas/1/"),
    ("get", "catalogo/carreras/"),
    ("get", "catalogo/carreras/1/"),
    ("get", "catalogo/institutos/"),
    ("get", "catalogo/institutos/1/"),
    ("get", "test/cuestionario/"),
    ("post", "test/resultado/"),
    ("post", "test/resultado/regenerar/"),
    ("get", "comunidad/publicaciones/"),
    ("get", "comunidad/opciones/"),
    ("get", "comunidad/autores/1/foto/"),
    ("get", "comunidad/adjuntos/1/"),
    ("get", "schema/"),
    ("get", "docs/"),
}


def _rutas(patrones, prefijo=""):
    for patron in patrones:
        ruta = prefijo + str(patron.pattern)
        if hasattr(patron, "url_patterns"):
            yield from _rutas(patron.url_patterns, ruta)
        else:
            yield ruta, patron.callback


def _metodos(vista):
    acciones = getattr(vista, "actions", None)  # ViewSet
    return [
        metodo for metodo in METODOS
        if (metodo in acciones if acciones else hasattr(vista.cls, metodo))
    ]


def _operaciones():
    """(método, ruta sin ``/api/v1/``), con 1 en lugar de cada id."""
    for ruta, vista in _rutas(get_resolver().url_patterns):
        if ruta.startswith(BASE):
            ruta = re.sub(r"\(\?P<\w+>[^)]+\)|<[^>]+>", "1", ruta)
            ruta = re.sub(r"[\^$]", "", ruta.removeprefix(BASE))
            for metodo in _metodos(vista):
                yield metodo, ruta


OPERACIONES = sorted(_operaciones())
PRIVADAS = [op for op in OPERACIONES if op not in PUBLICAS]
PANEL = [op for op in OPERACIONES if op[1].startswith("admin/")]


def _pedir(api, metodo, ruta):
    return getattr(api, metodo)(f"/{BASE}{ruta}", {}, format="json")


def test_las_publicas_existen():
    """Si una ruta cambia de nombre, se actualiza la lista."""
    assert PUBLICAS <= set(OPERACIONES)
    assert len(PANEL) > 20


@pytest.mark.parametrize("metodo, ruta", PRIVADAS)
def test_sin_sesion_responde_401(api, metodo, ruta):
    assert _pedir(api, metodo, ruta).status_code == 401


@pytest.mark.parametrize("metodo, ruta", PANEL)
def test_el_panel_rechaza_a_una_estudiante(api, estudiante, metodo, ruta):
    api.force_authenticate(estudiante)
    assert _pedir(api, metodo, ruta).status_code == 403
