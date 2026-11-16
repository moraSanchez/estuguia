"""Flujo web del test vocacional: envío, resultado, límite e historial."""
from unittest import mock

import pytest

from django.core.management import call_command
from django.urls import reverse

from apps.vocacional import ia
from apps.vocacional.ia.devolucion import IA, Devolucion
from apps.vocacional.models import ConsultaIA, TestRespuesta, TestResultado
from apps.web import views_test

pytestmark = pytest.mark.django_db

URL = "web:test_vocacional"


@pytest.fixture(autouse=True)
def banco():
    call_command("cargar_preguntas_test")


def _envio(**extra):
    datos = {"version": "1", "gusta": "Me gusta ayudar",
             "turno": "noche", "modalidad": "presencial"}
    datos.update({f"r{i}": 3 for i in range(24)})
    datos.update(extra)
    return datos


def _devolucion_ia(contexto, **_):
    return Devolucion(
        titulo="Hola", resumen="Resumen de la IA.", fortalezas=["Empatía"],
        areas=[{"area_id": a.area.pk, "nombre": a.area.nombre,
                "por_que": "Encaja."} for a in contexto.afines],
        carreras=[], proximos_pasos=[], fuente=IA, modelo="falso",
    )


def test_pagina_con_24_preguntas(client):
    respuesta = client.get(reverse(URL))
    assert respuesta.context["total_preguntas"] == 24
    assert [len(b) for b in respuesta.context["bloques"]] == [4] * 6
    assert "wa.me/5491137664032" in respuesta.content.decode()


def test_anonimo_ve_resultado_de_la_sesion(client, area, settings):
    settings.GEMINI_API_KEY = ""
    respuesta = client.post(reverse(URL), _envio())
    assert respuesta.url == reverse("web:test_resultado")
    resultado = client.get(respuesta.url)
    assert resultado.status_code == 200
    assert resultado.context["perfil"].codigo
    assert not TestResultado.objects.exists()


def test_con_sesion_guarda_historial(client, estudiante, area, settings):
    settings.GEMINI_API_KEY = "x"
    client.force_login(estudiante)
    with mock.patch.object(views_test.ia, "generar_devolucion",
                           side_effect=_devolucion_ia):
        respuesta = client.post(reverse(URL), _envio())
    resultado = TestResultado.objects.get()
    assert respuesta.url == reverse("web:test_resultado_guardado",
                                    args=[resultado.pk])
    assert resultado.estado == TestResultado.Estado.COMPLETO
    assert TestRespuesta.objects.filter(resultado=resultado).count() == 24
    assert resultado.respuestas_abiertas[0]["respuesta"] == "Me gusta ayudar"
    assert ConsultaIA.objects.filter(usuario=estudiante).count() == 1
    pagina = client.get(respuesta.url)
    assert "Resumen de la IA." in pagina.content.decode()
    perfil = client.get(reverse("web:perfil"))
    assert reverse("web:test_resultado_guardado",
                   args=[resultado.pk]) in perfil.content.decode()


def test_limite_diario_usa_respaldo(client, estudiante, area, settings):
    settings.GEMINI_API_KEY = "x"
    settings.IA_LIMITE_TESTS_DIARIOS = 1
    client.force_login(estudiante)
    ConsultaIA.objects.create(usuario=estudiante, exitosa=True)
    client.post(reverse(URL), _envio())
    devolucion = Devolucion.desde_json(
        TestResultado.objects.get().devolucion_ia
    )
    assert not devolucion.es_ia
    assert devolucion.motivo_respaldo == ia.MOTIVO_LIMITE
    assert ConsultaIA.objects.count() == 1  # no se consultó a la IA


def test_respuestas_incompletas(client):
    datos = _envio()
    del datos["r5"]
    respuesta = client.post(reverse(URL), datos)
    assert respuesta.url == reverse(URL)
    assert not TestResultado.objects.exists()


def test_resultado_ajeno_y_borrar(client, estudiante, administradora, area,
                                  settings):
    settings.GEMINI_API_KEY = ""
    client.force_login(estudiante)
    client.post(reverse(URL), _envio())
    resultado = TestResultado.objects.get()
    client.force_login(administradora)
    url = reverse("web:test_resultado_guardado", args=[resultado.pk])
    assert client.get(url).status_code == 404
    client.post(reverse("web:test_resultado_borrar", args=[resultado.pk]))
    assert TestResultado.objects.exists()  # no es suyo
    client.force_login(estudiante)
    client.post(reverse("web:test_resultado_borrar", args=[resultado.pk]))
    assert not TestResultado.objects.exists()


def test_fallo_de_la_ia_no_gasta_el_cupo(client, estudiante, area, settings):
    settings.GEMINI_API_KEY = "x"
    settings.IA_LIMITE_TESTS_DIARIOS = 1
    client.force_login(estudiante)
    ConsultaIA.objects.create(usuario=estudiante, exitosa=False)
    assert client.get(reverse(URL)).context["ia_restantes"] == 1
