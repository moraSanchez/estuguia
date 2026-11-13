"""Pruebas de la API pública de catálogo (RF04, RF05, CU03, CU04)."""
from datetime import timedelta
from decimal import Decimal

import pytest

from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import (
    AreaEstudio,
    Carrera,
    Instituto,
    Localidad,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)

pytestmark = pytest.mark.django_db

CARRERAS = reverse("api:catalogo:carrera-list")
INSTITUTOS = reverse("api:catalogo:instituto-list")


def ficha_carrera(pk):
    return reverse("api:catalogo:carrera-detail", args=[pk])


def ficha_instituto(pk):
    return reverse("api:catalogo:instituto-detail", args=[pk])


@pytest.fixture
def publicada(carrera, sede):
    """Analista de Sistemas, privada, presencial de noche en Palermo."""
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    OfertaSede.objects.create(
        carrera=carrera,
        sede=sede,
        modalidad=OfertaSede.Modalidad.PRESENCIAL,
        turnos="noche",
    )
    return carrera


@pytest.fixture
def otra_publicada(fuente):
    """Enfermería, estatal, a distancia en Morón, 2,5 años."""
    instituto = Instituto.objects.create(
        nombre="Escuela Estatal de Salud",
        gestion=Instituto.Gestion.ESTATAL,
    )
    moron = Localidad.objects.create(
        nombre="Morón", partido="Morón", provincia="Buenos Aires"
    )
    sede = Sede.objects.create(
        instituto=instituto, direccion="Calle 1", localidad=moron
    )
    salud = AreaEstudio.objects.create(nombre="Salud", codigo_riasec="S")
    carrera = Carrera.objects.create(
        instituto=instituto,
        area=salud,
        nombre="Enfermería",
        titulo="Enfermero/a",
        duracion_anios=Decimal("2.5"),
        fuente=fuente,
        estado=Carrera.Estado.PUBLICADA,
    )
    OfertaSede.objects.create(
        carrera=carrera,
        sede=sede,
        modalidad=OfertaSede.Modalidad.A_DISTANCIA,
        turnos="mañana, tarde",
    )
    return carrera


def _ids(respuesta):
    assert respuesta.status_code == 200, respuesta.data
    return [c["id"] for c in respuesta.data["results"]]


# ---------------------------------------------------------------------
# Listado y filtros de carreras
# ---------------------------------------------------------------------
def test_catalogo_es_publico_y_solo_muestra_publicadas(
    api, publicada, otra_publicada, instituto, area, fuente
):
    Carrera.objects.create(
        instituto=instituto, area=area, nombre="Borrador", titulo="X",
        duracion_anios=1, fuente=fuente,
    )
    respuesta = api.get(CARRERAS)

    # Orden por nombre: "Analista..." antes que "Enfermería".
    assert _ids(respuesta) == [publicada.id, otra_publicada.id]
    assert respuesta.data["count"] == 2
    tarjeta = respuesta.data["results"][0]
    assert tarjeta["instituto"]["nombre"] == "Instituto de Prueba"
    assert tarjeta["modalidades"] == ["presencial"]
    assert tarjeta["localidades"] == ["Palermo"]
    assert tarjeta["pendiente_de_actualizacion"] is False


@pytest.mark.parametrize(
    "params, esperada",
    [
        ({"q": "analista"}, "publicada"),
        ({"q": "salud palermo"}, None),  # cada palabra debe coincidir
        ({"q": "enfermero"}, "otra_publicada"),  # por título
        ({"q": "palermo"}, "publicada"),  # por localidad de la sede
        ({"gestion": "estatal"}, "otra_publicada"),
        ({"modalidad": "presencial"}, "publicada"),
        ({"turno": "Tarde"}, "otra_publicada"),
        ({"partido": "Morón"}, "otra_publicada"),
        ({"duracion_max": "2.5"}, "otra_publicada"),
    ],
)
def test_filtros_de_carreras(api, publicada, otra_publicada, params, esperada):
    carreras = {"publicada": publicada, "otra_publicada": otra_publicada}
    ids = _ids(api.get(CARRERAS, params))
    assert ids == ([carreras[esperada].id] if esperada else [])


def test_filtro_por_area_localidad_e_instituto(
    api, publicada, otra_publicada, sede
):
    assert _ids(api.get(CARRERAS, {"area": publicada.area_id})) == [
        publicada.id
    ]
    assert _ids(api.get(CARRERAS, {"localidad": sede.localidad_id})) == [
        publicada.id
    ]
    assert _ids(
        api.get(CARRERAS, {"instituto": otra_publicada.instituto_id})
    ) == [otra_publicada.id]


def test_modalidad_y_zona_sobre_la_misma_oferta(api, publicada, sede):
    # La carrera también se dicta a distancia, pero en otra localidad.
    moron = Localidad.objects.create(
        nombre="Morón", partido="Morón", provincia="Buenos Aires"
    )
    otra_sede = Sede.objects.create(
        instituto=publicada.instituto, direccion="Otra", localidad=moron
    )
    OfertaSede.objects.create(
        carrera=publicada, sede=otra_sede,
        modalidad=OfertaSede.Modalidad.A_DISTANCIA,
    )
    params = {"modalidad": "a_distancia", "localidad": sede.localidad_id}
    assert _ids(api.get(CARRERAS, params)) == []
    params["localidad"] = moron.id
    assert _ids(api.get(CARRERAS, params)) == [publicada.id]


def test_orden_por_duracion(api, publicada, otra_publicada):
    assert _ids(api.get(CARRERAS, {"orden": "duracion"})) == [
        otra_publicada.id,
        publicada.id,
    ]
    assert _ids(api.get(CARRERAS, {"orden": "-duracion"})) == [
        publicada.id,
        otra_publicada.id,
    ]


@pytest.mark.parametrize(
    "params",
    [{"modalidad": "otra"}, {"area": "abc"}, {"orden": "precio"}],
)
def test_parametros_invalidos(api, params):
    respuesta = api.get(CARRERAS, params)
    assert respuesta.status_code == 400
    assert next(iter(params)) in respuesta.data


def test_paginacion(api, publicada, otra_publicada):
    respuesta = api.get(CARRERAS, {"page_size": 1})
    assert respuesta.data["count"] == 2
    assert len(respuesta.data["results"]) == 1
    assert respuesta.data["next"] is not None


# ---------------------------------------------------------------------
# Ficha de carrera
# ---------------------------------------------------------------------
def test_ficha_de_carrera(api, publicada, fuente):
    hoy = timezone.localdate()
    PeriodoInscripcion.objects.create(
        carrera=publicada, ciclo_lectivo=hoy.year, fuente=fuente,
        fecha_inicio=hoy - timedelta(days=1),
        fecha_fin=hoy + timedelta(days=10),
    )
    respuesta = api.get(ficha_carrera(publicada.id))

    assert respuesta.status_code == 200
    datos = respuesta.data
    assert datos["titulo"] == "Analista de Sistemas"
    assert datos["fuente"]["url_o_documento"] == fuente.url_o_documento
    assert datos["ofertas"][0]["sede"]["localidad"]["nombre"] == "Palermo"
    assert datos["ofertas"][0]["turnos"] == "noche"
    assert datos["periodos_inscripcion"][0]["abierto"] is True
    assert "telefono" in datos["instituto"]  # canales de contacto (RF11)


def test_ficha_pendiente_de_actualizacion(api, publicada):
    publicada.verificado_en = timezone.now() - timedelta(days=200)
    publicada.save()
    respuesta = api.get(ficha_carrera(publicada.id))
    assert respuesta.data["pendiente_de_actualizacion"] is True


def test_ficha_de_borrador_no_existe(api, carrera):
    assert api.get(ficha_carrera(carrera.id)).status_code == 404


# ---------------------------------------------------------------------
# Institutos y tablas de referencia
# ---------------------------------------------------------------------
def test_institutos_solo_con_carreras_publicadas(
    api, publicada, otra_publicada
):
    Instituto.objects.create(nombre="Sin carreras", gestion="privada")
    respuesta = api.get(INSTITUTOS)

    assert _ids(respuesta) == [
        otra_publicada.instituto_id,
        publicada.instituto_id,
    ]
    assert respuesta.data["results"][1]["cantidad_carreras"] == 1


def test_filtros_de_institutos(api, publicada, otra_publicada):
    assert _ids(api.get(INSTITUTOS, {"q": "salud"})) == [
        otra_publicada.instituto_id
    ]
    assert _ids(api.get(INSTITUTOS, {"partido": "CABA"})) == [
        publicada.instituto_id
    ]


def test_ficha_de_instituto(api, publicada, instituto, area, fuente):
    Carrera.objects.create(
        instituto=instituto, area=area, nombre="Borrador", titulo="X",
        duracion_anios=1, fuente=fuente,
    )
    respuesta = api.get(ficha_instituto(instituto.id))

    assert respuesta.status_code == 200
    assert [c["id"] for c in respuesta.data["carreras"]] == [publicada.id]
    assert respuesta.data["sedes"][0]["direccion"] == "Av. Siempre Viva 123"
    assert respuesta.data["pendiente_de_actualizacion"] is True


def test_localidades_y_areas_sin_paginar(api, localidad, area):
    localidades = api.get(reverse("api:catalogo:localidad-list"))
    areas = api.get(reverse("api:catalogo:area-list"))

    assert localidades.data == [
        {"id": localidad.id, "nombre": "Palermo", "partido": "CABA",
         "provincia": "CABA"}
    ]
    assert areas.data[0]["nombre"] == "Tecnología"


@pytest.mark.parametrize(
    "params, esperadas",
    [
        ({"modalidad": ["presencial", "a_distancia"]}, 2),
        ({"gestion": ["privada", "estatal"]}, 2),
        ({"turno": ["noche", "tarde"]}, 2),
        ({"provincia": ["CABA"]}, 1),
        # Duraciones: 3 años (publicada) y 2,5 años (otra_publicada).
        ({"duracion": ["2_a_3"]}, 2),
        ({"duracion": ["hasta_2", "mas_de_3"]}, 0),
        ({"provincia": ["CABA", "Buenos Aires"]}, 2),
    ],
)
def test_filtros_con_varios_valores(
    api, publicada, otra_publicada, params, esperadas
):
    assert len(_ids(api.get(CARRERAS, params))) == esperadas
