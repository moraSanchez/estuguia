"""Las visitas internas no suman vistas (RF13, Sección 3.3).

Solo cuentan los visitantes sin sesión y las cuentas de estudiante. El
equipo de ESTUGUIA y las cuentas de los institutos no inflan el panel del
instituto, ni en la web ni en la API de la app.
"""
import pytest
from rest_framework.test import APIClient

from django.urls import reverse

from apps.cuentas.models import Usuario
from apps.estadisticas.models import AccesoInstitucional, EventoUso

from .conftest import NAVEGADOR

pytestmark = pytest.mark.django_db
Tipo = EventoUso.Tipo
APP = "EstuGuiaAndroid/1.0 (Linux; Android 15)"


@pytest.fixture
def cuentas(django_user_model, administradora, estudiante, publicada):
    """Una cuenta por caso, por nombre. ``None`` es sin sesión."""

    def crear(email, **datos):
        return django_user_model.objects.create_user(
            email=email, password="clave-segura-123", nombre="X", **datos
        )

    lector_propio = crear("propio@instituto.example",
                          rol=Usuario.Rol.LECTOR_INSTITUCIONAL)
    AccesoInstitucional.objects.create(
        usuario=lector_propio, instituto=publicada.instituto
    )
    otro = type(publicada.instituto).objects.create(
        nombre="Otro Instituto", gestion=publicada.instituto.gestion
    )
    lector_ajeno = crear("ajeno@instituto.example",
                         rol=Usuario.Rol.LECTOR_INSTITUCIONAL)
    AccesoInstitucional.objects.create(usuario=lector_ajeno, instituto=otro)
    return {
        "anonimo": None,
        "estudiante": estudiante,
        "administradora": administradora,
        "rol_administradora": crear("rol@estuguia.example",
                                    rol=Usuario.Rol.ADMINISTRADORA),
        "staff": crear("staff@estuguia.example", is_staff=True),
        "lector_propio": lector_propio,
        "lector_ajeno": lector_ajeno,
    }


CUENTAN = ["anonimo", "estudiante"]
NO_CUENTAN = ["administradora", "rol_administradora", "staff",
              "lector_propio", "lector_ajeno"]
CASOS = [(c, True) for c in CUENTAN] + [(c, False) for c in NO_CUENTAN]


def vistas(tipo=Tipo.VISTA_CARRERA):
    return EventoUso.objects.filter(tipo=tipo).count()


@pytest.mark.parametrize("cuenta, suma", CASOS)
def test_ficha_de_carrera_en_la_web(client, cuentas, publicada, cuenta,
                                    suma):
    if cuentas[cuenta]:
        client.force_login(cuentas[cuenta])
    respuesta = client.get(
        reverse("web:ficha_carrera", args=[publicada.pk]),
        HTTP_USER_AGENT=NAVEGADOR,
    )
    assert respuesta.status_code == 200
    assert vistas() == (1 if suma else 0)


@pytest.mark.parametrize("cuenta, suma", CASOS)
def test_ficha_de_instituto_en_la_web(client, cuentas, publicada, cuenta,
                                      suma):
    if cuentas[cuenta]:
        client.force_login(cuentas[cuenta])
    client.get(
        reverse("web:ficha_instituto", args=[publicada.instituto.pk]),
        HTTP_USER_AGENT=NAVEGADOR,
    )
    assert vistas(Tipo.VISTA_INSTITUTO) == (1 if suma else 0)


@pytest.mark.parametrize("cuenta, suma", CASOS)
def test_ficha_de_carrera_en_la_api(cuentas, publicada, cuenta, suma):
    api = APIClient()
    if cuentas[cuenta]:
        api.force_authenticate(cuentas[cuenta])
    respuesta = api.get(
        reverse("api:catalogo:carrera-detail", args=[publicada.pk]),
        HTTP_USER_AGENT=APP,
    )
    assert respuesta.status_code == 200
    assert vistas() == (1 if suma else 0)


def test_el_panel_del_instituto_solo_ve_vistas_externas(
    client, cuentas, publicada
):
    """Todos miran la carrera; el panel suma solo anónimo y estudiante."""
    url = reverse("web:ficha_carrera", args=[publicada.pk])
    for cuenta in CUENTAN + NO_CUENTAN:
        client.logout()
        if cuentas[cuenta]:
            client.force_login(cuentas[cuenta])
        client.get(url, HTTP_USER_AGENT=NAVEGADOR)
    client.logout()
    client.force_login(cuentas["lector_propio"])
    reporte = client.get(reverse("web:panel_instituto")).context["reporte"]
    assert reporte.totales["vistas_carreras"] == 2
