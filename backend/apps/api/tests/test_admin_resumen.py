"""API del panel del equipo: acceso y resumen (Bloque 10)."""
from unittest import mock

import pytest

from django.contrib.auth.models import AnonymousUser
from django.urls import reverse

from apps.api.permisos import es_equipo
from apps.catalogo.models import Carrera
from apps.comunidad.models import (
    Denuncia,
    DenunciaRespuesta,
    Publicacion,
    Respuesta,
)
from apps.cuentas import google
from apps.monitoreo.models import AlertaCambio, MonitorFuente
from apps.web.context_processors import es_equipo as es_equipo_web

pytestmark = pytest.mark.django_db

URL_RESUMEN = reverse("api:administracion:resumen")
CLAVE = "clave-segura-123"


def entrar(api, usuario):
    """Inicia sesión de verdad: el pedido viaja con el token JWT."""
    api.credentials()
    respuesta = api.post(
        "/api/v1/auth/login/",
        {"email": usuario.email, "password": CLAVE}, format="json",
    )
    assert respuesta.status_code == 200
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {respuesta.data['access']}")
    return respuesta.data["usuario"]


@pytest.fixture
def staff(django_user_model):
    """Del equipo sin ser superusuaria ni tener el rol administradora."""
    return django_user_model.objects.create_user(
        email="staff@estuguia.example", password=CLAVE, nombre="Mora",
        declara_mayor_18=True, is_staff=True,
    )


# ---------------------------------------------------------------------
# Permiso EsEquipo
# ---------------------------------------------------------------------
def test_sin_sesion_responde_401(api):
    assert api.get(URL_RESUMEN).status_code == 401


def test_estudiante_responde_403_con_el_texto_de_la_web(api, estudiante):
    entrar(api, estudiante)
    respuesta = api.get(URL_RESUMEN)
    assert respuesta.status_code == 403
    assert respuesta.data["detail"] == (
        "Esa sección es solo para el equipo de EstuGuía."
    )


@pytest.mark.parametrize("rol", ["administradora", "lector_institucional"])
def test_el_rol_solo_no_da_acceso(api, estudiante, rol):
    estudiante.rol = rol
    estudiante.save(update_fields=["rol"])
    assert entrar(api, estudiante)["es_equipo"] is False
    assert api.get(URL_RESUMEN).status_code == 403


def test_staff_y_superusuaria_entran(api, staff, administradora):
    for usuario in (staff, administradora):
        entrar(api, usuario)
        assert api.get(URL_RESUMEN).status_code == 200


def test_quitar_el_acceso_vale_con_el_token_vigente(api, staff):
    entrar(api, staff)
    assert api.get(URL_RESUMEN).status_code == 200
    staff.is_staff = False
    staff.save(update_fields=["is_staff"])
    assert api.get(URL_RESUMEN).status_code == 403


def test_solo_lectura(api, staff):
    entrar(api, staff)
    assert api.post(URL_RESUMEN).status_code == 405


def test_la_web_usa_la_misma_regla(staff, estudiante):
    for regla in (es_equipo, es_equipo_web):
        staff.is_active = True
        assert regla(staff) is True
        assert regla(estudiante) is False
        assert regla(AnonymousUser()) is False
        assert regla(None) is False
        staff.is_active = False
        assert regla(staff) is False


# ---------------------------------------------------------------------
# es_equipo al iniciar sesión
# ---------------------------------------------------------------------
def test_login_informa_es_equipo(api, staff, estudiante):
    assert entrar(api, staff)["es_equipo"] is True
    assert entrar(api, estudiante)["es_equipo"] is False


@pytest.mark.parametrize("es_staff", [True, False])
def test_google_informa_es_equipo(api, staff, es_staff):
    staff.is_staff = es_staff
    staff.google_sub = "google-staff"
    staff.save(update_fields=["is_staff", "google_sub"])
    identidad = google.IdentidadGoogle(
        sub="google-staff", email=staff.email, nombre=staff.nombre
    )
    with mock.patch("apps.cuentas.google.verificar_id_token",
                    return_value=identidad):
        respuesta = api.post(
            "/api/v1/auth/google/", {"id_token": "t"}, format="json"
        )
    assert respuesta.status_code == 200
    assert respuesta.data["usuario"]["es_equipo"] is es_staff


# ---------------------------------------------------------------------
# Contadores
# ---------------------------------------------------------------------
def test_resumen_vacio(api, staff):
    entrar(api, staff)
    assert api.get(URL_RESUMEN).json() == {
        "catalogo": {
            "borradores": 0, "publicadas": 0, "incompletas": 0,
            "listas_para_publicar": 0,
        },
        "alertas": {"abiertas": 0, "altas": 0},
        "moderacion": {
            "pendientes": 0, "denunciadas": 0, "ocultas": 0,
            "respuestas": 0, "por_revisar": 0,
        },
    }


def test_resumen_con_los_mismos_numeros_que_la_web(
    api, client, staff, estudiante, carrera, instituto, area, fuente
):
    # Catálogo: 2 borradores (1 incompleto), 1 publicada y 1 de baja.
    Carrera.objects.create(
        instituto=instituto, nombre="Enfermería", fuente=fuente
    )
    for nombre, estado in (("Diseño", "publicada"), ("Moda", "dada_de_baja")):
        Carrera.objects.create(
            instituto=instituto, nombre=nombre, titulo=nombre, area=area,
            duracion_anios=3, fuente=fuente, estado=estado,
        )
    # Alertas: 2 abiertas (1 alta) y 1 ya revisada de prioridad alta.
    monitor = MonitorFuente.objects.create(
        instituto=instituto, url="https://instituto.example"
    )
    for estado, prioridad in (
        ("pendiente", "alta"), ("error_fuente", "media"),
        ("revisada", "alta"),
    ):
        AlertaCambio.objects.create(
            monitor=monitor, estado=estado, prioridad=prioridad
        )
    # Moderación: 1 pendiente, 1 publicada con denuncia, 1 oculta y 1
    # respuesta pendiente.
    publicaciones = [
        Publicacion.objects.create(
            autor=estudiante, tipo="consulta", categoria="cursada",
            titulo="¿Cómo es la cursada?", texto="Quiero saber más.",
            relacion="aspirante", estado=estado,
        )
        for estado in ("pendiente", "publicada", "oculta")
    ]
    Denuncia.objects.create(publicacion=publicaciones[1], usuario=estudiante)
    DenunciaRespuesta.objects.create(
        respuesta=Respuesta.objects.create(
            publicacion=publicaciones[1], autor=estudiante, texto="Es linda.",
            relacion="aspirante",
        ),
        usuario=estudiante,
    )
    # Sin denuncias no suma: se publica al instante.
    Respuesta.objects.create(
        publicacion=publicaciones[1], autor=estudiante, texto="Otra.",
        relacion="aspirante",
    )

    entrar(api, staff)
    datos = api.get(URL_RESUMEN).json()

    assert datos == {
        "catalogo": {
            "borradores": 2, "publicadas": 1, "incompletas": 1,
            "listas_para_publicar": 1,
        },
        "alertas": {"abiertas": 2, "altas": 1},
        "moderacion": {
            "pendientes": 1, "denunciadas": 1, "ocultas": 1,
            "respuestas": 1, "por_revisar": 3,
        },
    }
    client.force_login(staff)
    web = client.get(reverse("web:panel")).context
    assert web["alertas"] == datos["alertas"]
    assert web["resumen_moderacion"] == datos["moderacion"]
    assert web["listas_para_publicar"] == (
        datos["catalogo"]["listas_para_publicar"]
    )
