"""Pruebas de los endpoints de autenticación (RF01, RF02, CU01)."""
import re
from unittest import mock

import pytest

from django.core import mail
from django.urls import reverse

from apps.cuentas import google
from apps.cuentas.models import Usuario

pytestmark = pytest.mark.django_db

URL = {
    nombre: reverse(f"api:autenticacion:{nombre}")
    for nombre in [
        "registro",
        "login",
        "google",
        "token_refrescar",
        "logout",
        "contrasena_recuperar",
        "contrasena_restablecer",
        "activacion_reenviar",
    ]
}

REGISTRO_VALIDO = {
    "email": "Nueva@Example.com",
    "nombre": "Sol",
    "password": "una-clave-larga-2026",
    "declara_mayor_18": True,
    "acepta_terminos": True,
}


# ---------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------
def test_registro_deja_la_cuenta_pendiente_y_manda_el_correo(api):
    respuesta = api.post(URL["registro"], REGISTRO_VALIDO, format="json")

    assert respuesta.status_code == 201
    # Como la web: sin tokens hasta activar la cuenta desde el correo.
    assert respuesta.data == {
        "pendiente": True,
        "email": "nueva@example.com",
        "correo_enviado": True,
        "espera_segundos": 60,
        "validez_horas": 24,
    }
    usuario = Usuario.objects.get(email="nueva@example.com")
    assert usuario.declara_mayor_18
    assert usuario.acepto_terminos
    assert usuario.verificacion_pendiente and not usuario.is_active
    assert len(mail.outbox) == 1
    assert "/cuenta/activar/" in mail.outbox[0].body


def test_registro_si_el_correo_falla_crea_la_cuenta_igual(api):
    with mock.patch(
        "apps.cuentas.servicios.send_mail", side_effect=OSError("SMTP caído")
    ):
        respuesta = api.post(URL["registro"], REGISTRO_VALIDO, format="json")

    assert respuesta.status_code == 201
    assert respuesta.data["correo_enviado"] is False
    usuario = Usuario.objects.get(email="nueva@example.com")
    assert usuario.verificacion_pendiente and not usuario.is_active
    assert len(mail.outbox) == 0


def test_recuperar_contrasena_si_el_correo_falla(api, estudiante):
    with mock.patch(
        "apps.cuentas.servicios.send_mail", side_effect=OSError("SMTP caído")
    ):
        respuesta = api.post(
            URL["contrasena_recuperar"],
            {"email": estudiante.email},
            format="json",
        )

    assert respuesta.status_code == 200


def test_registro_con_correo_pendiente(api):
    api.post(URL["registro"], REGISTRO_VALIDO, format="json")
    respuesta = api.post(URL["registro"], REGISTRO_VALIDO, format="json")

    assert respuesta.status_code == 400
    assert respuesta.data["code"] == "cuenta_pendiente"
    assert respuesta.data["email"] == [
        "Ya empezaste el registro con este correo. Revisá tu bandeja de "
        "entrada o pedí un nuevo enlace de activación."
    ]


@pytest.mark.parametrize("campo", ["declara_mayor_18", "acepta_terminos"])
def test_registro_exige_declaraciones(api, campo):
    datos = {**REGISTRO_VALIDO, campo: False}
    respuesta = api.post(URL["registro"], datos, format="json")

    assert respuesta.status_code == 400
    assert campo in respuesta.data
    assert not Usuario.objects.exists()


def test_registro_rechaza_correo_repetido_sin_importar_mayusculas(
    api, estudiante
):
    datos = {**REGISTRO_VALIDO, "email": "ESTUDIANTE@example.com"}
    respuesta = api.post(URL["registro"], datos, format="json")

    assert respuesta.status_code == 400
    assert respuesta.data["email"] == [
        "Este email ya está registrado. Iniciá sesión."
    ]
    assert "code" not in respuesta.data


def test_registro_valida_contrasena(api):
    datos = {**REGISTRO_VALIDO, "password": "123"}
    respuesta = api.post(URL["registro"], datos, format="json")

    assert respuesta.status_code == 400
    assert "password" in respuesta.data


# ---------------------------------------------------------------------
# Login, refresh y logout
# ---------------------------------------------------------------------
def test_login_con_correo_en_mayusculas(api, estudiante):
    respuesta = api.post(
        URL["login"],
        {"email": "ESTUDIANTE@example.com", "password": "clave-segura-123"},
        format="json",
    )

    assert respuesta.status_code == 200
    assert respuesta.data["usuario"]["id"] == estudiante.id


def test_login_con_contrasena_incorrecta(api, estudiante):
    respuesta = api.post(
        URL["login"],
        {"email": estudiante.email, "password": "otra"},
        format="json",
    )
    assert respuesta.status_code == 401
    assert respuesta.data == {
        "detail": "El email o la contraseña no son válidos. Por favor, "
        "revisá los datos.",
        "code": "credenciales_invalidas",
    }


def test_login_de_cuenta_pendiente(api):
    api.post(URL["registro"], REGISTRO_VALIDO, format="json")
    datos = {"email": "NUEVA@example.com",
             "password": REGISTRO_VALIDO["password"]}
    respuesta = api.post(URL["login"], datos, format="json")

    assert respuesta.status_code == 403
    assert respuesta.data["code"] == "cuenta_pendiente"
    assert respuesta.data["email"] == "nueva@example.com"
    assert respuesta.data["detail"].startswith(
        "Todavía no activaste tu cuenta.")


def test_login_de_cuenta_pendiente_con_otra_contrasena(api):
    # No revela que la cuenta existe a quien no sabe la contraseña.
    api.post(URL["registro"], REGISTRO_VALIDO, format="json")
    respuesta = api.post(
        URL["login"],
        {"email": "nueva@example.com", "password": "otra"},
        format="json",
    )
    assert respuesta.status_code == 401


def test_login_de_cuenta_inactiva(api, estudiante):
    estudiante.is_active = False
    estudiante.save()
    respuesta = api.post(
        URL["login"],
        {"email": estudiante.email, "password": "clave-segura-123"},
        format="json",
    )
    assert respuesta.status_code == 401


def _login(api):
    return api.post(
        URL["login"],
        {"email": "estudiante@example.com", "password": "clave-segura-123"},
        format="json",
    ).data


def test_refresh_rota_el_token(api, estudiante):
    refresh = _login(api)["refresh"]

    respuesta = api.post(
        URL["token_refrescar"], {"refresh": refresh}, format="json"
    )
    assert respuesta.status_code == 200
    assert respuesta.data["refresh"] != refresh

    # El refresh anterior quedó en la lista negra.
    otra = api.post(
        URL["token_refrescar"], {"refresh": refresh}, format="json"
    )
    assert otra.status_code == 401


def test_logout_invalida_el_refresh(api, estudiante):
    refresh = _login(api)["refresh"]

    respuesta = api.post(URL["logout"], {"refresh": refresh}, format="json")
    assert respuesta.status_code == 205

    otra = api.post(
        URL["token_refrescar"], {"refresh": refresh}, format="json"
    )
    assert otra.status_code == 401


def test_logout_con_token_invalido(api):
    respuesta = api.post(URL["logout"], {"refresh": "basura"}, format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["code"] == "token_invalido"


def test_limite_de_intentos(api):
    datos = {"email": "x@example.com", "password": "x"}
    # THROTTLE_RATES se lee de la configuración al importar DRF.
    with mock.patch(
        "rest_framework.throttling.ScopedRateThrottle.THROTTLE_RATES",
        {"autenticacion": "2/min"},
    ):
        codigos = [
            api.post(URL["login"], datos, format="json").status_code
            for _ in range(3)
        ]
    assert codigos == [401, 401, 429]


# ---------------------------------------------------------------------
# Google
# ---------------------------------------------------------------------
IDENTIDAD = google.IdentidadGoogle(
    sub="google-123", email="sol@gmail.com", nombre="Sol Gómez"
)


@pytest.fixture
def google_valido():
    with mock.patch(
        "apps.cuentas.google.verificar_id_token", return_value=IDENTIDAD
    ) as verificar:
        yield verificar


def test_google_cuenta_nueva_sin_declaraciones(api, google_valido):
    respuesta = api.post(URL["google"], {"id_token": "t"}, format="json")

    assert respuesta.status_code == 400
    assert respuesta.data["code"] == "faltan_declaraciones"
    assert not Usuario.objects.exists()


def test_google_crea_cuenta(api, google_valido):
    respuesta = api.post(
        URL["google"],
        {"id_token": "t", "declara_mayor_18": True, "acepta_terminos": True},
        format="json",
    )

    assert respuesta.status_code == 201
    usuario = Usuario.objects.get(google_sub="google-123")
    assert usuario.email == "sol@gmail.com"
    assert usuario.nombre == "Sol Gómez"
    assert usuario.acepto_terminos
    assert not usuario.has_usable_password()


def test_google_cuenta_existente_entra_sin_declaraciones(
    api, google_valido
):
    Usuario.objects.create_user(
        email="sol@gmail.com", nombre="Sol", google_sub="google-123"
    )
    respuesta = api.post(URL["google"], {"id_token": "t"}, format="json")
    assert respuesta.status_code == 200


def test_google_vincula_cuenta_de_correo(api, google_valido):
    usuario = Usuario.objects.create_user(
        email="sol@gmail.com", password="clave-segura-123", nombre="Sol"
    )
    respuesta = api.post(URL["google"], {"id_token": "t"}, format="json")

    assert respuesta.status_code == 200
    usuario.refresh_from_db()
    assert usuario.google_sub == "google-123"
    assert usuario.check_password("clave-segura-123")


def test_google_correo_vinculado_a_otro_google(api, google_valido):
    Usuario.objects.create_user(
        email="sol@gmail.com", nombre="Sol", google_sub="otro-sub"
    )
    respuesta = api.post(URL["google"], {"id_token": "t"}, format="json")
    assert respuesta.status_code == 409


def test_google_cuenta_inactiva(api, google_valido):
    Usuario.objects.create_user(
        email="sol@gmail.com",
        nombre="Sol",
        google_sub="google-123",
        is_active=False,
    )
    respuesta = api.post(URL["google"], {"id_token": "t"}, format="json")
    assert respuesta.status_code == 403


def test_google_token_invalido(api):
    with mock.patch(
        "apps.cuentas.google.verificar_id_token",
        side_effect=google.TokenGoogleInvalido("no"),
    ):
        respuesta = api.post(URL["google"], {"id_token": "t"}, format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["code"] == "token_google_invalido"


# ---------------------------------------------------------------------
# Recuperación de contraseña
# ---------------------------------------------------------------------
def _pedir_enlace(api, email):
    respuesta = api.post(
        URL["contrasena_recuperar"], {"email": email}, format="json"
    )
    assert respuesta.status_code == 200
    return respuesta


def test_recuperar_y_restablecer_contrasena(api, estudiante):
    _pedir_enlace(api, "ESTUDIANTE@example.com")

    assert len(mail.outbox) == 1
    correo = mail.outbox[0]
    assert correo.to == ["estudiante@example.com"]
    uid, token = re.search(
        r"/cuenta/restablecer/([^/]+)/([^/]+)/", correo.body
    ).groups()

    datos = {"uid": uid, "token": token, "password": "nueva-clave-2026"}
    respuesta = api.post(URL["contrasena_restablecer"], datos, format="json")
    assert respuesta.status_code == 200
    estudiante.refresh_from_db()
    assert estudiante.check_password("nueva-clave-2026")

    # El enlace se puede usar una sola vez.
    datos["password"] = "otra-clave-2026"
    otra = api.post(URL["contrasena_restablecer"], datos, format="json")
    assert otra.status_code == 400


def test_recuperar_no_revela_si_el_correo_existe(api):
    respuesta = _pedir_enlace(api, "nadie@example.com")
    assert len(mail.outbox) == 0
    assert "Si el email está registrado" in respuesta.data["detail"]


def test_recuperar_no_envia_a_cuentas_solo_google(api):
    Usuario.objects.create_user(
        email="sol@gmail.com", nombre="Sol", google_sub="google-123"
    )
    _pedir_enlace(api, "sol@gmail.com")
    assert len(mail.outbox) == 0


def test_restablecer_con_token_invalido(api, estudiante):
    respuesta = api.post(
        URL["contrasena_restablecer"],
        {"uid": "MQ", "token": "falso", "password": "nueva-clave-2026"},
        format="json",
    )
    assert respuesta.status_code == 400
    assert "token" in respuesta.data


# ---------------------------------------------------------------------
# Reenvío de la activación
# ---------------------------------------------------------------------
def test_reenviar_activacion(api, settings):
    settings.ACTIVACION_REENVIO_SEGUNDOS = 0
    api.post(URL["registro"], REGISTRO_VALIDO, format="json")
    mail.outbox.clear()
    from django.core.cache import cache
    cache.clear()  # la espera del registro

    respuesta = api.post(URL["activacion_reenviar"],
                         {"email": "nueva@example.com"}, format="json")

    assert respuesta.status_code == 200
    assert respuesta.data["limitado"] is False
    assert respuesta.data["detail"] == (
        "Si hay una cuenta pendiente con ese correo, te mandamos un "
        "enlace nuevo."
    )
    assert len(mail.outbox) == 1


def test_reenviar_activacion_muy_seguido(api):
    api.post(URL["registro"], REGISTRO_VALIDO, format="json")
    respuesta = api.post(URL["activacion_reenviar"],
                         {"email": "nueva@example.com"}, format="json")

    assert respuesta.data["limitado"] is True
    assert respuesta.data["detail"].startswith(
        "Ya te mandamos un enlace hace muy poco.")
    assert respuesta.data["espera_segundos"] == 60
    assert len(mail.outbox) == 1


def test_reenviar_no_revela_si_el_correo_existe(api):
    respuesta = api.post(URL["activacion_reenviar"],
                         {"email": "nadie@example.com"}, format="json")
    assert respuesta.status_code == 200
    assert respuesta.data["detail"].startswith("Si hay una cuenta")
    assert not mail.outbox


def test_reenviar_con_correo_invalido(api):
    respuesta = api.post(URL["activacion_reenviar"], {"email": "nada"},
                         format="json")
    assert respuesta.status_code == 400
    assert respuesta.data["email"] == ["Ingresá un correo electrónico válido."]
