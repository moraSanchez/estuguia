"""Pruebas de cuenta en el sitio: registro, login, Google, perfil y
recuperación de contraseña (RF01, RF02, RF03)."""
import re
from unittest import mock

import pytest

from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse

from apps.cuentas import google

pytestmark = pytest.mark.django_db
Usuario = get_user_model()

REGISTRO = {
    "nombre": "Sol",
    "apellido": "Gómez",
    "email": "Sol@Example.com",
    "password": "una-clave-larga-2026",
    "declara_mayor_18": "on",
    "acepta_terminos": "on",
}


def _logueada(client):
    return "_auth_user_id" in client.session


# ---------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------
def test_registro_crea_cuenta_pendiente_de_activacion(client):
    respuesta = client.post(reverse("web:registrarse"), REGISTRO)

    # La cuenta queda inactiva hasta abrir el enlace del correo (ver
    # apps/cuentas/tests/test_activacion.py).
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("web:activacion_enviada")
    usuario = Usuario.objects.get(email="sol@example.com")
    assert usuario.nombre == "Sol Gómez"
    assert usuario.declara_mayor_18 and usuario.acepto_terminos
    assert not usuario.is_active and usuario.verificacion_pendiente
    assert not _logueada(client)


@pytest.mark.parametrize("campo", ["declara_mayor_18", "acepta_terminos"])
def test_registro_exige_declaraciones(client, campo):
    datos = {k: v for k, v in REGISTRO.items() if k != campo}
    respuesta = client.post(reverse("web:registrarse"), datos)

    assert respuesta.status_code == 200
    assert campo in respuesta.context["form"].errors
    assert not Usuario.objects.exists()


def test_registro_con_email_repetido(client, estudiante):
    datos = {**REGISTRO, "email": "ESTUDIANTE@example.com"}
    respuesta = client.post(reverse("web:registrarse"), datos)
    assert "email" in respuesta.context["form"].errors


def test_registro_valida_contrasena(client):
    datos = {**REGISTRO, "password": "12345678"}
    respuesta = client.post(reverse("web:registrarse"), datos)
    assert "password" in respuesta.context["form"].errors


# ---------------------------------------------------------------------
# Login y logout
# ---------------------------------------------------------------------
def _login(client, **extra):
    return client.post(
        reverse("web:ingresar"),
        {
            "email": "ESTUDIANTE@example.com",
            "password": "clave-segura-123",
            **extra,
        },
    )


def test_login_correcto_sin_recordar(client, estudiante):
    respuesta = _login(client)

    assert respuesta.url == reverse("web:buscar")
    assert _logueada(client)
    assert client.session.get_expire_at_browser_close()


def test_login_recordando_la_sesion(client, estudiante):
    _login(client, recordar="on")
    assert not client.session.get_expire_at_browser_close()


def test_login_incorrecto(client, estudiante):
    respuesta = client.post(
        reverse("web:ingresar"),
        {"email": estudiante.email, "password": "otra"},
    )
    assert respuesta.status_code == 200
    assert respuesta.context["form"].non_field_errors()
    assert not _logueada(client)


@pytest.mark.parametrize(
    "destino, esperado",
    [("/perfil/", "/perfil/"), ("https://malicioso.example/", "/buscar/")],
)
def test_login_respeta_next_solo_si_es_seguro(
    client, estudiante, destino, esperado
):
    respuesta = _login(client, next=destino)
    assert respuesta.url == esperado


def test_salir_solo_por_post(client, estudiante):
    client.force_login(estudiante)
    assert client.get(reverse("web:salir")).status_code == 405
    client.post(reverse("web:salir"))
    assert not _logueada(client)


def test_boton_de_google_solo_con_client_id(client, settings):
    settings.GOOGLE_OAUTH_CLIENT_ID = ""
    settings.GOOGLE_OAUTH_WEB_CLIENT_ID = ""
    assert b"data-boton-google" not in client.get(
        reverse("web:ingresar")
    ).content
    settings.GOOGLE_OAUTH_WEB_CLIENT_ID = "web.apps.googleusercontent.com"
    assert b"data-boton-google" in client.get(
        reverse("web:ingresar")
    ).content


# ---------------------------------------------------------------------
# Google
# ---------------------------------------------------------------------
IDENTIDAD = google.IdentidadGoogle(
    sub="google-123", email="sol@gmail.com", nombre="Sol Gómez"
)


def _post_google(client):
    client.cookies["g_csrf_token"] = "abc"
    return client.post(
        reverse("web:ingresar_google"),
        {"credential": "token", "g_csrf_token": "abc"},
    )


def test_google_sin_token_csrf(client):
    respuesta = client.post(
        reverse("web:ingresar_google"), {"credential": "token"}
    )
    assert respuesta.status_code == 400


@mock.patch("apps.cuentas.google.verificar_id_token", return_value=IDENTIDAD)
def test_google_cuenta_nueva_pide_declaraciones(_verificar, client):
    respuesta = _post_google(client)
    assert respuesta.url == reverse("web:registrarse_google")
    assert not Usuario.objects.exists()

    sin_tildar = client.post(reverse("web:registrarse_google"), {})
    assert sin_tildar.status_code == 200
    assert not Usuario.objects.exists()

    respuesta = client.post(
        reverse("web:registrarse_google"),
        {"declara_mayor_18": "on", "acepta_terminos": "on"},
    )
    assert respuesta.url == reverse("web:perfil")
    usuario = Usuario.objects.get(google_sub="google-123")
    assert usuario.acepto_terminos
    assert _logueada(client)


@mock.patch("apps.cuentas.google.verificar_id_token", return_value=IDENTIDAD)
def test_google_cuenta_existente_entra_directo(_verificar, client):
    Usuario.objects.create_user(
        email="sol@gmail.com", nombre="Sol", google_sub="google-123"
    )
    respuesta = _post_google(client)
    assert respuesta.url == reverse("web:buscar")
    assert _logueada(client)


@mock.patch(
    "apps.cuentas.google.verificar_id_token",
    side_effect=google.TokenGoogleInvalido("Token inválido"),
)
def test_google_token_invalido(_verificar, client):
    respuesta = _post_google(client)
    assert respuesta.url == reverse("web:ingresar")
    assert not _logueada(client)


def test_registrarse_google_sin_sesion_vuelve_al_login(client):
    respuesta = client.get(reverse("web:registrarse_google"))
    assert respuesta.url == reverse("web:ingresar")


# ---------------------------------------------------------------------
# Perfil
# ---------------------------------------------------------------------
def test_perfil_requiere_sesion(client):
    respuesta = client.get(reverse("web:perfil"))
    assert respuesta.status_code == 302
    assert respuesta.url.startswith(reverse("web:ingresar"))


def test_editar_perfil(client, estudiante, localidad, area):
    client.force_login(estudiante)
    respuesta = client.post(
        reverse("web:perfil"),
        {
            "nombre": "Luna Pérez",
            "localidad": localidad.pk,
            "areas_interes": [area.pk],
        },
    )

    assert respuesta.url == reverse("web:perfil")
    estudiante.refresh_from_db()
    assert estudiante.nombre == "Luna Pérez"
    assert estudiante.localidad == localidad
    assert list(estudiante.areas_interes.all()) == [area]


def test_perfil_con_nombre_vacio(client, estudiante):
    client.force_login(estudiante)
    respuesta = client.post(reverse("web:perfil"), {"nombre": "   "})
    assert respuesta.status_code == 400
    assert "nombre" in respuesta.context["form"].errors


# ---------------------------------------------------------------------
# Recuperación de contraseña
# ---------------------------------------------------------------------
def test_recuperar_y_restablecer_desde_la_web(client, estudiante):
    client.post(
        reverse("web:recuperar_contrasena"),
        {"email": "estudiante@example.com"},
    )
    assert len(mail.outbox) == 1
    enlace = re.search(
        r"https?://[^/]+(/cuenta/restablecer/[^/]+/[^/]+/)",
        mail.outbox[0].body,
    ).group(1)

    # Django saca el token de la URL y redirige a .../set-password/.
    paso = client.get(enlace)
    assert paso.status_code == 302
    respuesta = client.post(
        paso.url,
        {
            "new_password1": "nueva-clave-2026",
            "new_password2": "nueva-clave-2026",
        },
    )
    assert respuesta.url == reverse("web:ingresar")
    estudiante.refresh_from_db()
    assert estudiante.check_password("nueva-clave-2026")


def test_enlace_de_restablecer_invalido(client, estudiante):
    respuesta = client.get(
        reverse("web:restablecer_contrasena", args=["MQ", "falso"])
    )
    assert respuesta.status_code == 200
    assert not respuesta.context["validlink"]


def test_login_del_equipo_va_al_panel(client, administradora):
    respuesta = client.post(
        reverse("web:ingresar"),
        {"email": administradora.email, "password": "clave-segura-123"},
    )
    assert respuesta.url == reverse("web:panel")
    assert client.get(reverse("web:ingresar")).url == reverse("web:panel")
