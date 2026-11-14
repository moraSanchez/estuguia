"""Datos disponibles en todas las plantillas del sitio."""
from django.conf import settings

# Pestaña de la barra de navegación que corresponde a cada vista.
PESTANAS = {
    "inicio": "inicio",
    "buscar": "buscar",
    "ficha_carrera": "buscar",
    "ficha_instituto": "buscar",
    "test_vocacional": "test",
    "comunidad": "comunidad",
    "comunidad_publicar": "comunidad",
    "panel": "panel",
}


def sitio(request):
    match = getattr(request, "resolver_match", None)
    seccion = match.url_name if match else ""
    return {
        # Sección activa del menú (para resaltar el link).
        "seccion": seccion,
        "pestana": PESTANAS.get(seccion, ""),
        # Client ID web de Google Sign-In; sin él no se muestra el botón.
        "google_client_id": settings.GOOGLE_OAUTH_WEB_CLIENT_ID,
        "contacto_email": settings.CONTACTO_EMAIL,
    }
