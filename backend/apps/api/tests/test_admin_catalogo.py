"""API del panel del equipo: revisión del catálogo (Bloque 12)."""
import re

import pytest

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.catalogo.models import Carrera
from apps.trazabilidad.models import Auditoria

pytestmark = pytest.mark.django_db

URL = reverse("api:administracion:catalogo")
URL_PUBLICAR = reverse("api:administracion:publicar-carreras")
URL_WEB = reverse("web:panel")


@pytest.fixture
def equipo(api, administradora):
    """La API con sesión del equipo."""
    api.force_authenticate(administradora)
    return api


@pytest.fixture
def crear(instituto, area, fuente):
    def _crear(nombre, *, completa=True, **datos):
        if completa:
            datos = {"area": area, "titulo": nombre, "duracion_anios": 3,
                     **datos}
        return Carrera.objects.create(
            instituto=instituto, fuente=fuente, nombre=nombre, **datos
        )
    return _crear


def publicar(api, *ids):
    return api.post(URL_PUBLICAR, {"carreras": ids}, format="json")


@pytest.mark.parametrize("con_sesion, codigo", [(False, 401), (True, 403)])
def test_solo_equipo(api, estudiante, carrera, con_sesion, codigo):
    if con_sesion:
        api.force_authenticate(estudiante)
    assert api.get(URL).status_code == codigo
    assert publicar(api, carrera.pk).status_code == codigo
    carrera.refresh_from_db()
    assert carrera.estado == "borrador"


# ---------------------------------------------------------------------
# Lectura
# ---------------------------------------------------------------------
def test_vacia(equipo):
    datos = equipo.get(URL).json()
    assert datos["carreras"] == []
    assert (datos["pagina"], datos["paginas"]) == (1, 1)
    assert datos["orden"] == "recientes"
    assert [o["etiqueta"] for o in datos["ordenes"]] == [
        "Más recientes", "Carrera (A – Z)", "Carrera (Z – A)",
        "Instituto (A – Z)", "Instituto (Z – A)",
    ]


def test_datos_de_una_carrera(equipo, crear, instituto, fuente):
    incompleta = crear("Moda", completa=False)
    dato, = equipo.get(URL).json()["carreras"]
    assert dato == {
        "id": incompleta.pk, "nombre": "Moda", "titulo": "",
        "instituto": instituto.nombre, "fuente": fuente.url_o_documento,
        "estado": "borrador",
        "faltan": incompleta.campos_faltantes_para_publicar(),
        "accion": "completar",
    }
    assert len(dato["faltan"]) == 3


@pytest.mark.parametrize("filtros", [
    {}, {"estado": "borrador"}, {"estado": "publicada"}, {"estado": "xx"},
    {"estado": "borrador", "incompletas": "1"}, {"q": "dis prueba"},
    {"orden": "nombre"}, {"orden": "-nombre"}, {"orden": "instituto"},
    {"orden": "xx"},
])
def test_mismo_contenido_y_botones_que_la_web(
    equipo, cliente_admin, crear, filtros
):
    crear("Diseño")
    crear("Moda", completa=False)
    crear("Enfermería", estado="publicada")
    crear("Disciplina vieja", estado="dada_de_baja")
    datos = equipo.get(URL, filtros).json()
    web = cliente_admin.get(URL_WEB, filtros)
    contexto = web.context
    assert [c["id"] for c in datos["carreras"]] == [
        c.pk for c in contexto["pagina"]
    ]
    assert datos["resumen"] == {
        **contexto["resumen"],
        "listas_para_publicar": contexto["listas_para_publicar"],
    }
    assert datos["alertas"] == contexto["alertas"]
    assert datos["orden"] == contexto["orden"]
    assert [tuple(e.values()) for e in datos["estados"]] == (
        contexto["estados"]
    )
    # Casillas y botones de cada fila.
    html = web.content.decode()
    publicables = [
        str(c["id"]) for c in datos["carreras"] if c["accion"] == "publicar"
    ]
    assert re.findall(r'name="carreras" value="(\d+)"', html) == publicables
    assert re.findall(r'name="publicar_una" value="(\d+)"', html) == (
        publicables
    )
    acciones = [c["accion"] for c in datos["carreras"]]
    assert html.count(">Completar datos</a>") == acciones.count("completar")
    assert html.count(">Revisar</a>") == acciones.count("revisar")


def test_paginas_de_25(equipo, crear):
    for n in range(26):
        crear(f"Carrera {n}")
    assert len(equipo.get(URL).json()["carreras"]) == 25
    ultima = equipo.get(URL, {"page": 99}).json()
    assert (ultima["pagina"], ultima["paginas"]) == (2, 2)
    assert len(ultima["carreras"]) == 1


def test_consultas_constantes(equipo, crear, django_assert_num_queries):
    crear("Una")
    with CaptureQueriesContext(connection) as antes:
        equipo.get(URL)
    for n in range(5):
        crear(f"Carrera {n}")
    with django_assert_num_queries(len(antes)):
        equipo.get(URL)


# ---------------------------------------------------------------------
# Publicar
# ---------------------------------------------------------------------
def test_publicar_verifica_y_audita(equipo, administradora, crear):
    elegida, otra = crear("Diseño"), crear("Enfermería")
    respuesta = publicar(equipo, elegida.pk)
    assert respuesta.status_code == 200
    assert respuesta.json() == {"mensajes": [{
        "nivel": "exito",
        "texto": "1 carrera(s) publicada(s) y verificada(s) hoy. "
                 "Ya se ven en el buscador.",
    }]}
    elegida.refresh_from_db()
    otra.refresh_from_db()
    assert elegida.estado == "publicada"
    assert elegida.verificado_en is not None
    assert otra.estado == "borrador"
    assert Auditoria.objects.filter(
        entidad="catalogo.Carrera", entidad_id=elegida.pk, campo="estado",
        admin=administradora,
    ).exists()


def test_las_incompletas_no_se_publican(equipo, crear):
    completa = crear("Diseño")
    incompletas = [crear(f"Moda {n}", completa=False) for n in range(7)]
    mensajes = publicar(
        equipo, completa.pk, *[c.pk for c in incompletas]
    ).json()["mensajes"]
    assert [m["nivel"] for m in mensajes] == ["exito"] + ["aviso"] * 6
    assert mensajes[1]["texto"].startswith("No se publicó «Moda ")
    assert mensajes[-1]["texto"] == (
        "Y 2 carrera(s) más sin publicar por falta de datos."
    )
    assert Carrera.objects.filter(estado="publicada").count() == 1


def test_mismos_mensajes_que_la_web(equipo, cliente_admin, crear):
    def par():
        return [crear("Diseño").pk, crear("Moda", completa=False).pk]

    api = publicar(equipo, *par()).json()["mensajes"]
    web = cliente_admin.post(URL_WEB, {"carreras": par()}, follow=True)
    assert [m["texto"] for m in api] == [
        str(m) for m in web.context["messages"]
    ]


def test_sin_seleccion(equipo):
    assert publicar(equipo).json() == {"mensajes": [
        {"nivel": "aviso", "texto": "Seleccioná al menos una carrera."},
    ]}


def test_dada_de_baja_no_se_reactiva(equipo, crear):
    baja = crear("Vieja", estado="dada_de_baja")
    assert publicar(equipo, baja.pk, 99999).json() == {"mensajes": []}
    baja.refresh_from_db()
    assert baja.estado == "dada_de_baja"


@pytest.mark.parametrize("cuerpo", [
    {}, {"carreras": "x"}, {"carreras": ["x"]}, {"carreras": [10**20]},
])
def test_cuerpo_invalido(equipo, cuerpo):
    assert equipo.post(URL_PUBLICAR, cuerpo,
                       format="json").status_code == 400
