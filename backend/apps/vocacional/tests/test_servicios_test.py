"""Servicios y selectors del test usados por la API de la app."""
import pytest

from django.core.management import call_command

from apps.vocacional import selectors, services
from apps.vocacional.models import TestResultado

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def banco():
    call_command("cargar_preguntas_test")


@pytest.fixture(autouse=True)
def sin_ia(settings):
    settings.GEMINI_API_KEY = ""


def test_bloques_de_cuatro():
    _, preguntas = selectors.preguntas_test()
    bloques = selectors.bloques_de(preguntas)
    assert [len(b) for b in bloques] == [4] * 6
    assert bloques[5][3][0] == 23


def test_responder_rechaza_version_y_respuestas():
    with pytest.raises(services.ErrorTest) as error:
        services.responder_test(None, "s", version=99, valores=[3] * 24,
                                preferencias={})
    assert error.value.codigo == "cuestionario_actualizado"
    with pytest.raises(services.ErrorTest) as error:
        services.responder_test(None, "s", version=1, valores=[3] * 20,
                                preferencias={})
    assert error.value.codigo == "faltan_respuestas"


def test_responder_sin_sesion_no_guarda(area):
    puntajes, preferencias, devolucion, resultado = services.responder_test(
        None, "s", version=1, valores=[4] * 24,
        preferencias={"turno": "noche", "zona": "Morón"},
    )
    assert resultado is None and TestResultado.objects.count() == 0
    assert set(puntajes) == set("RIASEC")
    assert preferencias["turno"] == "noche" and not devolucion.es_ia


def test_preferencias_guardadas_vuelven_igual(estudiante, area):
    *_, resultado = services.responder_test(
        estudiante, "", version=1, valores=[3] * 24,
        preferencias={"gusta": "Dibujar", "evitar": "Hablar en público",
                      "zona": "CABA", "turno": "tarde",
                      "modalidad": "a_distancia"},
    )
    assert selectors.preferencias_guardadas(resultado) == {
        "gusta": "Dibujar", "evitar": "Hablar en público", "zona": "CABA",
        "turno": "tarde", "modalidad": "a_distancia",
    }
    mostrar = selectors.resultado_para_mostrar(
        selectors.puntajes_de(resultado), resultado.devolucion_ia,
        selectors.preferencias_guardadas(resultado),
    )
    assert mostrar["modalidad"] == "a_distancia"
    assert [d["destacada"] for d in mostrar["dimensiones"]].count(True) == (
        len(mostrar["codigo"]))
    resumen = selectors.historial_resumido(estudiante)[0]
    assert resumen.codigo == mostrar["codigo"] and resumen.con_ia is False
