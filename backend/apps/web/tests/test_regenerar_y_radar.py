"""Regenerar el análisis con IA de un resultado y gráfico radar."""
import re
from unittest import mock

import pytest

from django.core.management import call_command
from django.urls import reverse

from apps.vocacional import riasec
from apps.vocacional.ia.devolucion import IA, Devolucion
from apps.vocacional.models import ConsultaIA, TestResultado
from apps.web import views_test

pytestmark = pytest.mark.django_db

URL = "web:test_vocacional"


@pytest.fixture(autouse=True)
def banco():
    call_command("cargar_preguntas_test")


def _envio():
    datos = {"version": "1", "gusta": "Me gusta ayudar", "turno": "noche"}
    datos.update({f"r{i}": 3 for i in range(24)})
    return datos


def _devolucion_ia(contexto, **_):
    return Devolucion(
        titulo="Hola", resumen="Resumen regenerado por la IA.",
        fortalezas=["Empatía"],
        areas=[{"area_id": a.area.pk, "nombre": a.area.nombre,
                "por_que": "Encaja."} for a in contexto.afines],
        carreras=[{"carrera_id": c.pk, "area_id": a.area.pk,
                   "motivo": "Motivo IA."} for c, a in contexto.elegidas],
        proximos_pasos=[], fuente=IA, modelo="falso",
    )


def test_regenerar_resultado_guardado(client, estudiante, carrera, area,
                                      settings):
    settings.GEMINI_API_KEY = ""  # el test se guarda con el respaldo
    client.force_login(estudiante)
    client.post(reverse(URL), _envio())
    resultado = TestResultado.objects.get()
    antes = Devolucion.desde_json(resultado.devolucion_ia)
    assert not antes.es_ia
    url = reverse("web:test_resultado_guardado", args=[resultado.pk])
    pagina = client.get(url).content.decode()
    assert "Regenerar análisis con IA" in pagina
    assert "orientativa" not in pagina  # sin cartel ni etiqueta

    settings.GEMINI_API_KEY = "x"
    with mock.patch.object(views_test.ia, "generar_devolucion",
                           side_effect=_devolucion_ia):
        client.post(reverse("web:test_resultado_regenerar",
                            args=[resultado.pk]))
    resultado.refresh_from_db()
    despues = Devolucion.desde_json(resultado.devolucion_ia)
    assert despues.es_ia
    # Mismas carreras, en el mismo orden.
    assert ([c["carrera_id"] for c in despues.carreras]
            == [c["carrera_id"] for c in antes.carreras])
    assert "Regenerar" not in client.get(url).content.decode()


def test_regenerar_respeta_el_limite(client, estudiante, area, settings):
    settings.GEMINI_API_KEY = ""
    client.force_login(estudiante)
    client.post(reverse(URL), _envio())
    resultado = TestResultado.objects.get()
    settings.GEMINI_API_KEY = "x"
    settings.IA_LIMITE_TESTS_DIARIOS = 1
    ConsultaIA.objects.create(usuario=estudiante, exitosa=True)
    with mock.patch.object(views_test.ia, "generar_devolucion") as generar:
        client.post(reverse("web:test_resultado_regenerar",
                            args=[resultado.pk]))
    generar.assert_not_called()


def test_regenerar_en_la_sesion(client, area, settings):
    settings.GEMINI_API_KEY = ""
    client.post(reverse(URL), _envio())
    settings.GEMINI_API_KEY = "x"
    with mock.patch.object(views_test.ia, "generar_devolucion",
                           side_effect=_devolucion_ia):
        client.post(reverse("web:test_resultado_regenerar_sesion"))
    pagina = client.get(reverse("web:test_resultado")).content.decode()
    assert "Resumen regenerado por la IA." in pagina


def test_radar_con_coordenadas_validas():
    perfil = riasec.perfil_desde_puntajes(
        {"R": 0, "I": 75, "A": 0, "S": 100, "E": 0, "C": 25}
    )
    radar = views_test._radar(perfil)
    for eje in radar["ejes"]:
        for clave in ("x", "y", "lx", "ly"):
            assert re.fullmatch(r"\d+\.\d", eje[clave])
    assert len(radar["perfil"].split()) == 6  # solo los 6 vértices
