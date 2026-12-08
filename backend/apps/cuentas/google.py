"""Google Sign-In (RF01, Sección 7).

- Verificación del ID token: la app Android lo manda a la API. Se valida
  la firma, el emisor, el vencimiento y que haya sido emitido para alguno
  de nuestros client IDs (``GOOGLE_OAUTH_CLIENT_IDS``).
- Sitio web: flujo OAuth 2.0 con redirección (código de autorización).
  El botón es propio y no depende del script de Google, que no se dibuja
  en http://127.0.0.1 ni con algunos bloqueadores. El servidor cambia el
  código por el ID token usando ``GOOGLE_OAUTH_CLIENT_SECRET``.
"""
from dataclasses import dataclass
from urllib.parse import urlencode

import requests
from google.auth import exceptions as google_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from django.conf import settings

URL_AUTORIZACION = "https://accounts.google.com/o/oauth2/v2/auth"
URL_TOKEN = "https://oauth2.googleapis.com/token"
TIEMPO_MAXIMO_SEGUNDOS = 10


class TokenGoogleInvalido(Exception):
    """El ID token no es válido o no se puede verificar."""


class GoogleNoConfigurado(Exception):
    """Falta el client ID o el client secret para el flujo web."""


@dataclass(frozen=True)
class IdentidadGoogle:
    sub: str
    email: str
    nombre: str


def verificar_id_token(token, nonce=None):
    """Valida el ID token y devuelve la identidad de la persona.

    Con ``nonce`` (flujo web) exige que el token lo traiga. Lanza
    ``TokenGoogleInvalido`` si el token no sirve.
    """
    client_ids = settings.GOOGLE_OAUTH_CLIENT_IDS
    if not client_ids:
        raise TokenGoogleInvalido(
            "Google Sign-In no está configurado (GOOGLE_OAUTH_CLIENT_IDS)."
        )
    try:
        datos = id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            audience=client_ids,
            clock_skew_in_seconds=10,
        )
    except (ValueError, google_exceptions.GoogleAuthError) as error:
        raise TokenGoogleInvalido(
            "El token de Google no es válido."
        ) from error

    if nonce is not None and datos.get("nonce") != nonce:
        raise TokenGoogleInvalido("El token de Google no es válido.")
    email = datos.get("email")
    if not email or not datos.get("email_verified"):
        raise TokenGoogleInvalido(
            "La cuenta de Google no tiene un correo verificado."
        )
    return IdentidadGoogle(
        sub=datos["sub"],
        email=email.lower(),
        nombre=datos.get("name") or email.split("@")[0],
    )


# ---------------------------------------------------------------------
# Flujo web con redirección (código de autorización)
# ---------------------------------------------------------------------
def client_id_web():
    """Client ID del botón web (vacío = sin botón de Google)."""
    return (
        settings.GOOGLE_OAUTH_CLIENT_ID or settings.GOOGLE_OAUTH_WEB_CLIENT_ID
    )


def flujo_web_configurado():
    return bool(client_id_web() and settings.GOOGLE_OAUTH_CLIENT_SECRET)


def url_autorizacion(*, redirect_uri, state, nonce):
    """Pantalla de Google para elegir la cuenta y dar permiso."""
    if not flujo_web_configurado():
        raise GoogleNoConfigurado(
            "Faltan GOOGLE_OAUTH_CLIENT_ID o GOOGLE_OAUTH_CLIENT_SECRET."
        )
    parametros = {
        "client_id": client_id_web(),
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "prompt": "select_account",
        "access_type": "online",
    }
    return f"{URL_AUTORIZACION}?{urlencode(parametros)}"


def identidad_desde_codigo(*, code, redirect_uri, nonce):
    """Cambia el código por el ID token y devuelve la identidad.

    Lanza ``TokenGoogleInvalido`` si Google rechaza el código o el token
    no es válido.
    """
    if not flujo_web_configurado():
        raise GoogleNoConfigurado(
            "Faltan GOOGLE_OAUTH_CLIENT_ID o GOOGLE_OAUTH_CLIENT_SECRET."
        )
    try:
        respuesta = requests.post(
            URL_TOKEN,
            data={
                "code": code,
                "client_id": client_id_web(),
                "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=TIEMPO_MAXIMO_SEGUNDOS,
        )
        datos = respuesta.json()
    except (requests.RequestException, ValueError) as error:
        raise TokenGoogleInvalido(
            "No pudimos comunicarnos con Google. Probá de nuevo."
        ) from error
    token = datos.get("id_token")
    if respuesta.status_code != 200 or not token:
        raise TokenGoogleInvalido(
            "Google no aceptó el inicio de sesión. Probá de nuevo."
        )
    return verificar_id_token(token, nonce=nonce)
