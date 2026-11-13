import pytest
from pgvector.django import CosineDistance

from django.db import IntegrityError

from apps.vocacional.models import (
    EMBEDDING_DIMENSIONES,
    CarreraEmbedding,
    DimensionRiasec,
    TestPregunta,
    TestRespuesta,
    TestResultado,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def pregunta():
    return TestPregunta.objects.create(
        texto="Me gusta resolver problemas lógicos.",
        dimension=DimensionRiasec.INVESTIGADOR,
        version=1,
    )


@pytest.fixture
def resultado(estudiante):
    return TestResultado.objects.create(usuario=estudiante, version_test=1)


def test_resultado_nuevo_en_curso(resultado):
    assert resultado.estado == TestResultado.Estado.EN_CURSO
    assert resultado.respuestas_abiertas == []
    assert resultado.devolucion_ia == ""


def test_respuesta_unica_por_resultado_y_pregunta(resultado, pregunta):
    TestRespuesta.objects.create(
        resultado=resultado, pregunta=pregunta, valor=4
    )
    with pytest.raises(IntegrityError):
        TestRespuesta.objects.create(
            resultado=resultado, pregunta=pregunta, valor=2
        )


@pytest.mark.parametrize("valor", [0, 6])
def test_respuesta_valor_fuera_de_escala(resultado, pregunta, valor):
    with pytest.raises(IntegrityError):
        TestRespuesta.objects.create(
            resultado=resultado, pregunta=pregunta, valor=valor
        )


def test_busqueda_por_similitud_con_pgvector(carrera):
    vector = [0.0] * EMBEDDING_DIMENSIONES
    vector[0] = 1.0
    CarreraEmbedding.objects.create(
        carrera=carrera, contenido="Analista de Sistemas",
        embedding=vector, modelo="prueba",
    )
    mas_cercana = CarreraEmbedding.objects.order_by(
        CosineDistance("embedding", vector)
    ).first()
    assert mas_cercana.carrera == carrera
