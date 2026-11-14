"""Fixtures compartidas por las pruebas de todas las apps."""
from datetime import date

import pytest

from apps.catalogo.models import (
    AreaEstudio,
    Carrera,
    Instituto,
    Localidad,
    Sede,
)
from apps.trazabilidad.models import FuenteDato


@pytest.fixture
def fuente():
    return FuenteDato.objects.create(
        tipo=FuenteDato.Tipo.SITIO_WEB_OFICIAL,
        url_o_documento="https://instituto.example/carreras",
        fecha_obtencion=date(2026, 3, 1),
    )


@pytest.fixture
def localidad():
    return Localidad.objects.create(
        nombre="Palermo", partido="CABA", provincia="CABA"
    )


@pytest.fixture
def instituto():
    return Instituto.objects.create(
        nombre="Instituto de Prueba", gestion=Instituto.Gestion.PRIVADA
    )


@pytest.fixture
def sede(instituto, localidad):
    return Sede.objects.create(
        instituto=instituto, direccion="Av. Siempre Viva 123",
        localidad=localidad,
    )


@pytest.fixture
def area():
    return AreaEstudio.objects.create(
        nombre="Tecnología", codigo_riasec="IR"
    )


@pytest.fixture
def carrera(instituto, area, fuente):
    return Carrera.objects.create(
        instituto=instituto,
        area=area,
        nombre="Analista de Sistemas",
        titulo="Analista de Sistemas",
        duracion_anios=3,
        fuente=fuente,
    )


@pytest.fixture
def administradora(django_user_model):
    return django_user_model.objects.create_superuser(
        email="admin@estuguia.example",
        password="clave-segura-123",
        nombre="Agustina",
    )


@pytest.fixture
def cliente_admin(client, administradora):
    """Cliente de Django con sesión iniciada como administradora."""
    client.force_login(administradora)
    return client


@pytest.fixture
def estudiante(django_user_model):
    return django_user_model.objects.create_user(
        email="Estudiante@Example.com",
        password="clave-segura-123",
        nombre="Luna",
        declara_mayor_18=True,
    )
