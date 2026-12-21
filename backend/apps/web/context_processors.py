"""Datos disponibles en todas las plantillas del sitio."""
from functools import lru_cache, partial

from django.conf import settings

# Pestaña de la barra de navegación que corresponde a cada vista.
PESTANAS = {
    "inicio": "inicio",
    "buscar": "buscar",
    "ficha_carrera": "buscar",
    "ficha_instituto": "buscar",
    "test_vocacional": "test",
    "test_resultado_guardado": "test",
    "comunidad": "comunidad",
    "comunidad_publicar": "comunidad",
    "comunidad_notificaciones": "comunidad",
    "panel": "panel",
    "panel_moderacion": "panel",
    "panel_monitoreo": "panel",
    "panel_solicitudes": "panel",
    "panel_solicitud": "panel",
    "panel_instituto": "panel",
    "panel_instituto_consultas": "panel",
    "panel_instituto_consulta": "panel",
    "panel_instituto_planes": "panel",
    "panel_instituto_plan_confirmar": "panel",
    "panel_instituto_comprobante": "panel",
    "panel_carrera": "panel",
}


def es_equipo(usuario):
    """Equipo de EstuGuia: staff o superusuario activo."""
    return bool(
        usuario is not None
        and usuario.is_authenticated
        and usuario.is_active
        and (usuario.is_staff or usuario.is_superuser)
    )


def es_lector_institucional(usuario):
    return bool(
        usuario is not None
        and usuario.is_authenticated
        and getattr(usuario, "rol", "") == "lector_institucional"
    )


def _avisos(usuario):
    """Los puntos rojos de la barra: «Mis consultas» y «Comunidad».

    Con una sola consulta a la base para las dos cantidades.
    """
    if usuario is None or not usuario.is_authenticated:
        return {"consultas": 0, "comunidad": 0}
    if es_lector_institucional(usuario):
        # Su barra no tiene «Mis consultas» ni el punto de «Comunidad»:
        # solo la campana de la página de la comunidad lo pide.
        from apps.comunidad.selectors import notificaciones_sin_leer

        return {"consultas": 0, "comunidad": notificaciones_sin_leer(usuario)}
    from apps.interacciones.services import avisos_sin_leer

    return avisos_sin_leer(usuario)


def _consultas_pendientes_instituto(usuario):
    if not es_lector_institucional(usuario):
        return 0
    from apps.interacciones.services import (
        consultas_pendientes_del_instituto,
    )

    from .views_institucional import instituto_del_lector

    return consultas_pendientes_del_instituto(instituto_del_lector(usuario))


def _client_id_google():
    from apps.cuentas.google import client_id_web

    return client_id_web()


def _una_vez(funcion, *argumentos):
    """Se calcula solo si la plantilla lo usa, y una sola vez por página."""
    return lru_cache(maxsize=1)(partial(funcion, *argumentos))


def sitio(request):
    usuario = getattr(request, "user", None)
    avisos = _una_vez(_avisos, usuario)
    institucional = es_lector_institucional(usuario)
    match = getattr(request, "resolver_match", None)
    seccion = match.url_name if match else ""
    return {
        # Sección activa del menú (para resaltar el link).
        "seccion": seccion,
        "pestana": PESTANAS.get(seccion, ""),
        # Solo el equipo ve la pestaña del panel (staff o superusuario).
        "es_equipo": es_equipo(getattr(request, "user", None)),
        # Lector institucional: ve la pestaña de su panel de solo lectura.
        "es_lector_institucional": es_lector_institucional(
            getattr(request, "user", None)
        ),
        # Client ID web de Google Sign-In; sin él no se muestra el botón.
        "google_client_id": _client_id_google(),
        "contacto_email": settings.CONTACTO_EMAIL,
        # Respuestas de institutos sin leer (punto en «Mis consultas»).
        "consultas_sin_leer": lambda: avisos()["consultas"],
        # Respuestas sin leer en publicaciones propias (campana de
        # Comunidad, igual que el punto de «Mis consultas»).
        "comunidad_sin_leer": lambda: avisos()["comunidad"],
        # Punto de la pestaña «Comunidad» en la barra y el menú del
        # celular; las cuentas institucionales no lo tienen.
        "punto_comunidad": lambda: (
            0 if institucional else avisos()["comunidad"]
        ),
        # Instituto: consultas sin abrir o con mensajes sin leer.
        "consultas_pendientes_instituto": _una_vez(
            _consultas_pendientes_instituto, getattr(request, "user", None)
        ),
    }
