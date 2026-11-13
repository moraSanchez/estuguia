import pytest

from django.db import IntegrityError

from apps.interacciones.models import Favorito, Lead

pytestmark = pytest.mark.django_db


def test_favorito_unico_por_usuario_y_carrera(estudiante, carrera):
    Favorito.objects.create(usuario=estudiante, carrera=carrera)
    with pytest.raises(IntegrityError):
        Favorito.objects.create(usuario=estudiante, carrera=carrera)


def test_lead_nuevo_pendiente_con_consentimiento(estudiante, carrera):
    lead = Lead.objects.create(usuario=estudiante, carrera=carrera)
    assert lead.estado == Lead.Estado.PENDIENTE
    assert lead.consentimiento_en is not None
    assert lead.revocado_en is None
