"""API del panel del equipo: «Nueva carrera» (Bloque 19)."""
import pytest

from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.catalogo.models import Carrera
from apps.trazabilidad.models import Auditoria, FuenteDato

pytestmark = pytest.mark.django_db

URL = reverse("api:administracion:carreras")
CATALOGO = reverse("api:administracion:catalogo")


@pytest.fixture
def equipo(api, administradora):
    api.force_authenticate(administradora)
    return api


def agregar(api, **datos):
    return api.post(URL, datos, format="json")


def test_queda_en_borrador_y_auditada(
    equipo, administradora, instituto, fuente
):
    respuesta = agregar(
        equipo, instituto=instituto.pk, nombre="Enfermería",
        fuente=fuente.pk, estado="publicada",
    )
    assert respuesta.status_code == 201
    datos = respuesta.json()
    assert datos["mensaje"].startswith("«Enfermería» agregada en borrador.")
    carrera = Carrera.objects.get()
    assert datos["carrera"]["id"] == carrera.pk
    assert datos["carrera"]["faltan"]
    assert carrera.estado == Carrera.Estado.BORRADOR
    assert carrera.verificado_en is None
    assert (carrera.instituto, carrera.fuente) == (instituto, fuente)
    registros = Auditoria.objects.filter(entidad_id=carrera.pk)
    assert {(r.admin, r.fuente) for r in registros} == {
        (administradora, fuente)
    }


def test_se_completa_y_publica_en_el_editor(equipo, instituto, fuente, area):
    pk = agregar(
        equipo, instituto=instituto.pk, nombre="Enfermería",
        fuente=fuente.pk,
    ).json()["carrera"]["id"]
    respuesta = equipo.patch(
        reverse("api:administracion:carrera", args=[pk]),
        {"titulo": "Enfermera/o", "area": area.pk, "duracion_anios": "3",
         "publicar": True},
        format="json",
    )
    assert respuesta.json()["carrera"]["estado"] == "publicada"


def test_con_una_fuente_nueva(equipo, instituto):
    respuesta = agregar(
        equipo, instituto=instituto.pk, nombre="Enfermería",
        nueva_fuente_tipo="sitio_web_oficial",
        nueva_fuente_url="https://instituto.example/carreras",
        nueva_fuente_fecha="2026-12-01",
    )
    assert respuesta.status_code == 201
    assert Carrera.objects.get().fuente == FuenteDato.objects.get()


def test_errores_por_campo(equipo):
    respuesta = agregar(equipo)
    assert respuesta.status_code == 400
    assert set(respuesta.json()) == {"instituto", "nombre", "fuente"}
    respuesta = agregar(
        equipo, instituto=999, nombre="X",
        nueva_fuente_url="https://x.example", nueva_fuente_fecha="2026-12-01",
    )
    assert set(respuesta.json()) == {"instituto", "nueva_fuente_tipo"}
    assert not Carrera.objects.exists()
    assert not FuenteDato.objects.exists()


def test_pide_el_permiso_de_agregar(
    api, django_user_model, instituto, fuente
):
    staff = django_user_model.objects.create_user(
        email="staff@estuguia.example", password="clave-segura-123",
        nombre="Staff", declara_mayor_18=True, is_staff=True,
    )
    datos = {
        "instituto": instituto.pk, "nombre": "X", "fuente": fuente.pk,
    }
    api.force_authenticate(staff)
    assert api.get(CATALOGO).json()["puede_crear"] is False
    assert agregar(api, **datos).status_code == 403
    staff.user_permissions.add(Permission.objects.get(codename="add_carrera"))
    api.force_authenticate(django_user_model.objects.get(pk=staff.pk))
    assert api.get(CATALOGO).json()["puede_crear"] is True
    assert agregar(api, **datos).status_code == 201


def test_opciones_con_los_institutos(equipo, instituto):
    datos = equipo.get(
        reverse("api:administracion:opciones-carrera")
    ).json()
    assert datos["institutos"] == [
        {"id": instituto.pk, "etiqueta": instituto.nombre}
    ]
