"""Rutas del sitio web con plantillas de Django."""
from django.urls import path

from . import views

app_name = "web"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("buscar/", views.buscar, name="buscar"),
    path("carreras/<int:pk>/", views.ficha_carrera, name="ficha_carrera"),
    path(
        "institutos/<int:pk>/",
        views.ficha_instituto,
        name="ficha_instituto",
    ),
    path("test-vocacional/", views.test_vocacional, name="test_vocacional"),
    # Comunidad: consultas y reseñas (decisión 04)
    path("comunidad/", views.comunidad, name="comunidad"),
    path(
        "comunidad/publicar/",
        views.comunidad_publicar,
        name="comunidad_publicar",
    ),
    path(
        "comunidad/<int:pk>/votar/",
        views.comunidad_votar,
        name="comunidad_votar",
    ),
    path(
        "comunidad/<int:pk>/responder/",
        views.comunidad_responder,
        name="comunidad_responder",
    ),
    path(
        "comunidad/<int:pk>/denunciar/",
        views.comunidad_denunciar,
        name="comunidad_denunciar",
    ),
    # Panel de revisión del catálogo (solo equipo)
    path("panel/", views.panel, name="panel"),
    path(
        "panel/carreras/<int:pk>/",
        views.panel_carrera,
        name="panel_carrera",
    ),
    path(
        "panel/moderacion/",
        views.panel_moderacion,
        name="panel_moderacion",
    ),
    path("terminos/", views.terminos, name="terminos"),
    path("privacidad/", views.privacidad, name="privacidad"),
    # Cuenta
    path("ingresar/", views.ingresar, name="ingresar"),
    path("registrarse/", views.registrarse, name="registrarse"),
    path("ingresar/google/", views.ingresar_google, name="ingresar_google"),
    path(
        "registrarse/google/",
        views.registrarse_google,
        name="registrarse_google",
    ),
    path("salir/", views.salir, name="salir"),
    path("perfil/", views.perfil, name="perfil"),
    path("perfil/foto/", views.foto_perfil, name="foto_perfil"),
    path(
        "cuenta/recuperar/",
        views.recuperar_contrasena,
        name="recuperar_contrasena",
    ),
    # Enlace del correo de recuperación (apps.cuentas.servicios).
    path(
        "cuenta/restablecer/<uidb64>/<token>/",
        views.RestablecerContrasenaView.as_view(),
        name="restablecer_contrasena",
    ),
]
