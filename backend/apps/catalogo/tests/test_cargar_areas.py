"""Comando cargar_areas_estudio: idempotente y sin borrar áreas."""
import pytest

from django.core.management import call_command

from apps.catalogo.management.commands.cargar_areas_estudio import (
    AREAS_INICIALES,
)
from apps.catalogo.models import AreaEstudio

pytestmark = pytest.mark.django_db


def test_carga_y_es_idempotente():
    call_command("cargar_areas_estudio")
    call_command("cargar_areas_estudio")
    assert AreaEstudio.objects.count() == len(AREAS_INICIALES)


def test_actualiza_codigo_y_respeta_las_otras():
    AreaEstudio.objects.create(nombre="tecnología e informática",
                               codigo_riasec="R")
    AreaEstudio.objects.create(nombre="Área propia", codigo_riasec="C")
    call_command("cargar_areas_estudio")
    assert AreaEstudio.objects.get(
        nombre__iexact="Tecnología e Informática"
    ).codigo_riasec == "IC"
    assert AreaEstudio.objects.filter(nombre="Área propia").exists()
    assert AreaEstudio.objects.count() == len(AREAS_INICIALES) + 1


def test_simular_no_guarda():
    call_command("cargar_areas_estudio", simular=True)
    assert not AreaEstudio.objects.exists()
