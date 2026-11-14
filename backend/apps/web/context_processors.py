"""Datos disponibles en todas las plantillas del sitio."""
from django.conf import settings


def sitio(request):
    match = getattr(request, "resolver_match", None)
    return {
        # Sección activa del menú (para resaltar el link).
        "seccion": match.url_name if match else "",
        # Client ID web de Google Sign-In; sin él no se muestra el botón.
        "google_client_id": settings.GOOGLE_OAUTH_WEB_CLIENT_ID,
        "contacto_email": settings.CONTACTO_EMAIL,
    }
