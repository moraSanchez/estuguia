"""Pruebas de la API de perfil (RF03, CU02)."""
import pytest

from django.urls import reverse

from apps.catalogo.models import AreaEstudio

pytestmark = pytest.mark.django_db

URL = reverse("api:perfil:detalle")


def test_perfil_requiere_sesion(api):
    assert api.get(URL).status_code == 401


def test_ver_perfil(api_logueada, estudiante):
    respuesta = api_logueada.get(URL)

    assert respuesta.status_code == 200
    assert respuesta.data["email"] == estudiante.email
    assert respuesta.data["localidad"] is None
    assert respuesta.data["areas_interes"] == []
    assert respuesta.data["tiene_contrasena"] is True
    assert respuesta.data["tiene_google"] is False


def test_perfil_con_jwt(api, estudiante):
    tokens = api.post(
        reverse("api:autenticacion:login"),
        {"email": estudiante.email, "password": "clave-segura-123"},
        format="json",
    ).data
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert api.get(URL).status_code == 200


def test_editar_nombre_zona_y_areas(api_logueada, estudiante, localidad, area):
    otra = AreaEstudio.objects.create(nombre="Salud", codigo_riasec="S")
    respuesta = api_logueada.patch(
        URL,
        {
            "nombre": "  Luna Pérez ",
            "localidad_id": localidad.id,
            "areas_interes_ids": [area.id, otra.id, area.id],
        },
        format="json",
    )

    assert respuesta.status_code == 200
    assert respuesta.data["nombre"] == "Luna Pérez"
    assert respuesta.data["localidad"]["nombre"] == "Palermo"
    assert {a["nombre"] for a in respuesta.data["areas_interes"]} == {
        "Tecnología",
        "Salud",
    }
    estudiante.refresh_from_db()
    assert estudiante.localidad == localidad
    assert estudiante.areas_interes.count() == 2


def test_reemplazar_y_vaciar_areas(api_logueada, estudiante, area):
    estudiante.areas_interes.add(area)

    respuesta = api_logueada.patch(
        URL, {"areas_interes_ids": []}, format="json"
    )
    assert respuesta.status_code == 200
    assert respuesta.data["areas_interes"] == []


def test_borrar_zona(api_logueada, estudiante, localidad):
    estudiante.localidad = localidad
    estudiante.save()

    respuesta = api_logueada.patch(URL, {"localidad_id": None}, format="json")
    assert respuesta.status_code == 200
    assert respuesta.data["localidad"] is None


def test_patch_parcial_no_toca_lo_demas(api_logueada, estudiante, area):
    estudiante.areas_interes.add(area)

    api_logueada.patch(URL, {"nombre": "Otra"}, format="json")
    assert estudiante.areas_interes.count() == 1


def test_campos_de_solo_lectura(api_logueada, estudiante):
    api_logueada.patch(
        URL,
        {"email": "otro@example.com", "rol": "administradora"},
        format="json",
    )
    estudiante.refresh_from_db()
    assert estudiante.email == "estudiante@example.com"
    assert estudiante.rol == "estudiante"


@pytest.mark.parametrize(
    "datos, campo",
    [
        ({"nombre": "   "}, "nombre"),
        ({"localidad_id": 9999}, "localidad_id"),
        ({"areas_interes_ids": [9999]}, "areas_interes_ids"),
    ],
)
def test_validaciones(api_logueada, datos, campo):
    respuesta = api_logueada.patch(URL, datos, format="json")
    assert respuesta.status_code == 400
    assert campo in respuesta.data


def test_put_no_permitido(api_logueada):
    assert api_logueada.put(URL, {}, format="json").status_code == 405
