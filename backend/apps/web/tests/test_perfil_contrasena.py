"""Tarjeta «Seguridad» del perfil: cambiar o crear la contraseña."""
import pytest

from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db

ACTUAL = "clave-segura-123"
NUEVA = "otra-clave-456"
RUTA = "/perfil/contrasena/"


def _enviar(client, **datos):
    return client.post(
        RUTA, {"actual": ACTUAL, "nueva": NUEVA, "repetida": NUEVA, **datos}
    )


@pytest.fixture
def cuenta_google(django_user_model):
    return django_user_model.objects.create_user(
        email="google@example.com", nombre="Sol", google_sub="123",
        declara_mayor_18=True,
    )


def test_cambiar_mantiene_la_sesion_y_confirma(client, estudiante):
    client.force_login(estudiante)
    respuesta = _enviar(client)
    assert respuesta.url == reverse("web:perfil") + "#seguridad"
    estudiante.refresh_from_db()
    assert estudiante.check_password(NUEVA)

    pagina = client.get(reverse("web:perfil"))
    assert pagina.status_code == 200  # la sesión sigue abierta
    html = pagina.content.decode()
    assert "Tu contraseña se actualizó." in html
    assert "data-mensaje" not in html  # en la tarjeta, sin cartel flotante
    # La confirmación se muestra una sola vez.
    otra = client.get(reverse("web:perfil")).content.decode()
    assert "Tu contraseña se actualizó." not in otra


def test_cierra_las_otras_sesiones(client, estudiante):
    otro = Client()
    otro.force_login(estudiante)
    client.force_login(estudiante)
    _enviar(client)
    assert otro.get(reverse("web:perfil")).status_code == 302


@pytest.mark.parametrize("datos, campo, mensaje", [
    ({"actual": "equivocada"}, "actual", "actual no es correcta"),
    ({"actual": ""}, "actual", "requerido"),
    ({"repetida": "distinta-789"}, "repetida", "no coinciden"),
    ({"nueva": "corta1", "repetida": "corta1"}, "nueva", "corta"),
    ({"nueva": "9481736250", "repetida": "9481736250"}, "nueva", "dígitos"),
])
def test_errores_en_su_campo(client, estudiante, datos, campo, mensaje):
    client.force_login(estudiante)
    respuesta = _enviar(client, **datos)
    assert respuesta.status_code == 400
    errores = respuesta.context["form_contrasena"].errors
    assert list(errores) == [campo] and mensaje in errores[campo][0]
    html = respuesta.content.decode()
    assert errores[campo][0] in html
    assert 'value="Luna"' in html  # el resto del perfil sigue a la vista
    assert NUEVA not in html and ACTUAL not in html
    estudiante.refresh_from_db()
    assert estudiante.check_password(ACTUAL)


def test_cuenta_google_crea_su_contrasena(client, cuenta_google):
    client.force_login(cuenta_google)
    html = client.get(reverse("web:perfil")).content.decode()
    assert "vinculada con Google" in html and 'name="actual"' not in html

    respuesta = client.post(RUTA, {"nueva": NUEVA, "repetida": NUEVA})
    assert respuesta.status_code == 302
    cuenta_google.refresh_from_db()
    assert cuenta_google.check_password(NUEVA)
    assert cuenta_google.google_sub == "123"  # Google sigue sirviendo
    html = client.get(reverse("web:perfil")).content.decode()
    assert "Ya podés ingresar también" in html and 'name="actual"' in html


def test_no_se_saltea_la_contrasena_actual(client, estudiante):
    client.force_login(estudiante)
    respuesta = client.post(RUTA, {"nueva": NUEVA, "repetida": NUEVA})
    assert respuesta.status_code == 400
    estudiante.refresh_from_db()
    assert estudiante.check_password(ACTUAL)


def test_pide_sesion_y_get_vuelve_al_perfil(client, estudiante):
    assert reverse("web:ingresar") in _enviar(client).url
    client.force_login(estudiante)
    assert client.get(RUTA).url == reverse("web:perfil")
