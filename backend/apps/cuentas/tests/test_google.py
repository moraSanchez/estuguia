"""Pruebas de la verificación del ID token de Google."""
from unittest import mock

import pytest

from apps.cuentas import google

DATOS_TOKEN = {
    "sub": "google-123",
    "email": "Sol@Gmail.com",
    "email_verified": True,
    "name": "Sol Gómez",
}


@pytest.fixture(autouse=True)
def client_ids(settings):
    settings.GOOGLE_OAUTH_CLIENT_IDS = ["web.apps.googleusercontent.com"]


def _verificar(datos=None, error=None):
    with mock.patch.object(
        google.id_token,
        "verify_oauth2_token",
        return_value=datos,
        side_effect=error,
    ) as verificar:
        resultado = google.verificar_id_token("token")
    return resultado, verificar


def test_token_valido_devuelve_identidad():
    identidad, verificar = _verificar(DATOS_TOKEN)

    assert identidad == google.IdentidadGoogle(
        sub="google-123", email="sol@gmail.com", nombre="Sol Gómez"
    )
    assert verificar.call_args.kwargs["audience"] == [
        "web.apps.googleusercontent.com"
    ]


def test_token_con_firma_invalida():
    with pytest.raises(google.TokenGoogleInvalido):
        _verificar(error=ValueError("firma"))


def test_correo_no_verificado():
    with pytest.raises(google.TokenGoogleInvalido):
        _verificar({**DATOS_TOKEN, "email_verified": False})


def test_sin_client_ids_configurados(settings):
    settings.GOOGLE_OAUTH_CLIENT_IDS = []
    with pytest.raises(google.TokenGoogleInvalido):
        google.verificar_id_token("token")
