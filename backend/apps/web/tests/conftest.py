"""Fixtures de las pruebas del sitio web."""
import pytest

from django.utils import timezone

from apps.catalogo.models import Carrera, OfertaSede


@pytest.fixture
def publicada(carrera, sede):
    """Analista de Sistemas publicada, presencial de noche en Palermo."""
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    OfertaSede.objects.create(
        carrera=carrera,
        sede=sede,
        modalidad=OfertaSede.Modalidad.PRESENCIAL,
        turnos="noche",
    )
    return carrera
