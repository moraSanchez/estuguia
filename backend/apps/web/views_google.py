"""«Continuar con Google» en el sitio: flujo OAuth 2.0 con redirección.

1. ``google_iniciar`` guarda ``state`` y ``nonce`` en la sesión y manda a
   la pantalla de Google.
2. Google vuelve a ``google_callback`` con un código; el servidor lo
   cambia por el ID token (con el client secret), lo valida y sigue con
   las mismas reglas de cuentas que la API (``servicios``).

No usa el script de Google en la página: el botón es propio y siempre
se ve, también en http://127.0.0.1 y con bloqueadores de terceros.
"""
import logging
import secrets

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET

from apps.cuentas import google

from .views import _ingresar_con_identidad

logger = logging.getLogger(__name__)
SESION_OAUTH = "google_oauth"


def _redirect_uri(request):
    return settings.GOOGLE_OAUTH_REDIRECT_URI or request.build_absolute_uri(
        reverse("web:google_callback")
    )


def _siguiente_seguro(request):
    destino = request.GET.get("next", "")
    if destino and url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return destino
    return ""


@require_GET
def google_iniciar(request):
    if not google.client_id_web():
        return redirect("web:ingresar")
    if not google.flujo_web_configurado():
        logger.error(
            "Falta GOOGLE_OAUTH_CLIENT_SECRET para «Continuar con Google»."
        )
        messages.error(
            request,
            "Falta GOOGLE_OAUTH_CLIENT_SECRET en el .env para ingresar con "
            "Google." if settings.DEBUG else
            "El ingreso con Google no está disponible en este momento. "
            "Usá tu correo y contraseña.",
        )
        return redirect("web:ingresar")
    redirect_uri = _redirect_uri(request)
    estado = {
        "state": secrets.token_urlsafe(32),
        "nonce": secrets.token_urlsafe(32),
        "redirect_uri": redirect_uri,
        "next": _siguiente_seguro(request),
    }
    request.session[SESION_OAUTH] = estado
    return redirect(google.url_autorizacion(
        redirect_uri=redirect_uri,
        state=estado["state"],
        nonce=estado["nonce"],
    ))


@require_GET
def google_callback(request):
    # Un solo uso: el state no sirve dos veces.
    estado = request.session.pop(SESION_OAUTH, None)
    if request.GET.get("error"):
        messages.info(request, "Cancelaste el ingreso con Google.")
        return redirect("web:ingresar")
    state = request.GET.get("state", "")
    if not estado or not secrets.compare_digest(
        state, estado.get("state", "")
    ):
        messages.error(
            request,
            "El ingreso con Google venció o no es válido. Probá de nuevo.",
        )
        return redirect("web:ingresar")
    try:
        identidad = google.identidad_desde_codigo(
            code=request.GET.get("code", ""),
            redirect_uri=estado["redirect_uri"],
            nonce=estado["nonce"],
        )
    except (google.TokenGoogleInvalido, google.GoogleNoConfigurado) as error:
        logger.warning("Ingreso con Google rechazado: %s", error)
        messages.error(request, str(error))
        return redirect("web:ingresar")
    return _ingresar_con_identidad(
        request, identidad, declaraciones=False,
        destino=estado.get("next") or None,
    )
