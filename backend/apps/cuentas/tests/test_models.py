import pytest

from django.db import IntegrityError

from apps.cuentas.models import Usuario

pytestmark = pytest.mark.django_db


def test_crear_estudiante_normaliza_correo_y_rol_por_defecto(estudiante):
    assert estudiante.email == "estudiante@example.com"
    assert estudiante.rol == Usuario.Rol.ESTUDIANTE
    assert estudiante.check_password("clave-segura-123")
    assert not estudiante.is_staff


def test_crear_superusuario_es_administradora():
    admin = Usuario.objects.create_superuser(
        email="admin@estuguia.ar", password="x", nombre="Admin"
    )
    assert admin.es_administradora
    assert admin.is_staff and admin.is_superuser
    assert admin.declara_mayor_18
    assert admin.acepto_terminos


def test_estudiante_sin_terminos_aceptados_por_defecto(estudiante):
    assert estudiante.acepta_terminos_en is None
    assert not estudiante.acepto_terminos


def test_get_by_natural_key_no_distingue_mayusculas(estudiante):
    assert Usuario.objects.get_by_natural_key(
        "ESTUDIANTE@example.com"
    ) == estudiante


def test_usuario_google_sin_contrasena_y_google_sub_unico():
    Usuario.objects.create_user(
        email="a@gmail.com", nombre="A", google_sub="123"
    )
    usuario = Usuario.objects.get(email="a@gmail.com")
    assert not usuario.has_usable_password()
    with pytest.raises(IntegrityError):
        Usuario.objects.create_user(
            email="b@gmail.com", nombre="B", google_sub="123"
        )


def test_varios_usuarios_sin_google_sub(estudiante):
    # google_sub es opcional: NULL no choca con la restricción UNIQUE.
    otro = Usuario.objects.create_user(
        email="otro@example.com", password="x", nombre="Otro"
    )
    assert estudiante.google_sub is None and otro.google_sub is None


def test_areas_de_interes_unicas(estudiante, area):
    estudiante.areas_interes.add(area)
    estudiante.areas_interes.add(area)
    assert estudiante.areas_interes.count() == 1
