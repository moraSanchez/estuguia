"""Fixtures de las pruebas de estadísticas."""
import pytest

from django.utils import timezone

from apps.catalogo.models import Carrera, OfertaSede

NAVEGADOR = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
)


@pytest.fixture
def publicada(carrera, sede):
    """Analista de Sistemas publicada, con sede en Palermo (CABA)."""
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    OfertaSede.objects.create(
        carrera=carrera, sede=sede, modalidad=OfertaSede.Modalidad.PRESENCIAL
    )
    return carrera


@pytest.fixture
def crear_usuarios(django_user_model):
    """Crea ``n`` estudiantes distintos."""
    contador = {"n": 0}

    def crear(n, **extra):
        usuarios = []
        for _ in range(n):
            contador["n"] += 1
            usuarios.append(django_user_model.objects.create_user(
                email=f"estudiante{contador['n']}@example.com",
                password="clave-segura-123",
                nombre=f"Estudiante {contador['n']}",
                declara_mayor_18=True,
                **extra,
            ))
        return usuarios

    return crear
