from datetime import date, timedelta

import pytest

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from apps.catalogo.models import (
    AreaEstudio,
    Carrera,
    OfertaSede,
    PeriodoInscripcion,
)

pytestmark = pytest.mark.django_db


def test_carrera_nueva_es_borrador(carrera):
    assert carrera.estado == Carrera.Estado.BORRADOR


def test_oferta_sede_unica_por_carrera_y_sede(carrera, sede):
    OfertaSede.objects.create(
        carrera=carrera, sede=sede,
        modalidad=OfertaSede.Modalidad.PRESENCIAL,
    )
    with pytest.raises(IntegrityError):
        OfertaSede.objects.create(
            carrera=carrera, sede=sede,
            modalidad=OfertaSede.Modalidad.A_DISTANCIA,
        )


def test_periodo_inscripcion_rechaza_fechas_invertidas(carrera, fuente):
    with pytest.raises(IntegrityError):
        PeriodoInscripcion.objects.create(
            carrera=carrera, ciclo_lectivo=2027, fuente=fuente,
            fecha_inicio=date(2027, 3, 1), fecha_fin=date(2027, 2, 1),
        )


def test_pendiente_de_actualizacion(carrera):
    assert carrera.pendiente_de_actualizacion  # nunca verificada
    carrera.verificado_en = timezone.now() - timedelta(days=30)
    assert not carrera.pendiente_de_actualizacion
    carrera.verificado_en = timezone.now() - timedelta(days=200)
    assert carrera.pendiente_de_actualizacion


def test_codigo_riasec_valida_letras():
    area = AreaEstudio(nombre="X", codigo_riasec="XYZ")
    with pytest.raises(ValidationError):
        area.full_clean()
