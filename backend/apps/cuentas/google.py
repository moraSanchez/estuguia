"""Verificación del ID token de Google Sign-In (RF01, Sección 7).

La app Android y la web obtienen un ID token de Google y lo mandan a la
API. Acá se valida la firma, el emisor, el vencimiento y que el token
haya sido emitido para alguno de nuestros client IDs
(``GOOGLE_OAUTH_CLIENT_IDS``).
"""
from dataclasses import dataclass

from google.auth import exceptions as google_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from django.conf import settings


class TokenGoogleInvalido(Exception):
    """El ID token no es válido o no se puede verificar."""


@dataclass(frozen=True)
class IdentidadGoogle:
    sub: str
    email: str
    nombre: str


def verificar_id_token(token):
    """Valida el ID token y devuelve la identidad de la persona.

    Lanza ``TokenGoogleInvalido`` si el token no sirve.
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
