"""Tarjeta «Seguridad» de la app: cambiar o crear la contraseña, con el
mismo formulario que ``web:perfil_contrasena``."""
import pytest

from django.urls import reverse

pytestmark = pytest.mark.django_db

URL = reverse("api:perfil:contrasena")
NUEVA = "otra-clave-segura-456"


def test_pide_sesion(api):
    assert api.post(URL, {}, format="json").status_code == 401


def test_cambiar(api_logueada, estudiante):
    respuesta = api_logueada.post(URL, {
        "actual": "clave-segura-123", "nueva": NUEVA, "repetida": NUEVA,
    }, format="json")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["mensaje"] == "Tu contraseña se actualizó."
    assert datos["perfil"]["tiene_contrasena"] is True
    estudiante.refresh_from_db()
    assert estudiante.check_password(NUEVA)


@pytest.mark.parametrize("cuerpo, campo, mensaje", [
    ({"actual": "incorrecta", "nueva": NUEVA, "repetida": NUEVA},
     "actual", "La contraseña actual no es correcta."),
    ({"nueva": NUEVA, "repetida": NUEVA}, "actual", None),
    ({"actual": "clave-segura-123", "nueva": NUEVA, "repetida": "otra"},
     "repetida", "Las contraseñas no coinciden."),
    ({"actual": "clave-segura-123", "nueva": "123", "repetida": "123"},
     "nueva", None),
])
def test_errores_por_campo(api_logueada, estudiante, cuerpo, campo,
                           mensaje):
    respuesta = api_logueada.post(URL, cuerpo, format="json")
    assert respuesta.status_code == 400
    errores = respuesta.json()
    assert campo in errores
    assert all(isinstance(m, str) for m in errores[campo])
    if mensaje:
        assert errores[campo] == [mensaje]
    estudiante.refresh_from_db()
    assert estudiante.check_password("clave-segura-123")


def test_cuenta_de_google_crea_la_primera(api, django_user_model):
    usuario = django_user_model.objects.create_user(
        email="sol@gmail.com", password=None, nombre="Sol",
        google_sub="google-123",
    )
    assert not usuario.has_usable_password()
    api.force_authenticate(usuario)
    respuesta = api.post(URL, {"nueva": NUEVA, "repetida": NUEVA},
                         format="json")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["mensaje"] == (
        "¡Listo! Ya podés ingresar también con tu email y contraseña."
    )
    assert datos["perfil"]["tiene_contrasena"] is True
    usuario.refresh_from_db()
    assert usuario.check_password(NUEVA)


def test_cuerpo_que_no_es_un_objeto(api_logueada):
    respuesta = api_logueada.post(URL, [], format="json")
    assert respuesta.status_code == 400
    assert set(respuesta.json()) == {"actual", "nueva", "repetida"}
