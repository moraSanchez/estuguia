"""Rutas de la cuenta: /api/v1/cuenta/"""
from django.urls import path

from . import views

app_name = "cuenta"

urlpatterns = [
    path("favoritos/", views.FavoritosView.as_view(), name="favoritos"),
    path(
        "favoritos/<int:carrera_id>/",
        views.FavoritoView.as_view(),
        name="favorito",
    ),
    path("solicitudes/", views.SolicitudesView.as_view(), name="solicitudes"),
    path(
        "solicitudes/<int:pk>/revocar/",
        views.RevocarSolicitudView.as_view(),
        name="revocar",
    ),
    path("consultas/", views.ConsultasView.as_view(), name="consultas"),
    path(
        "consultas/<int:pk>/",
        views.ConsultaView.as_view(),
        name="consulta",
    ),
    path(
        "consultas/<int:pk>/mensajes/",
        views.MensajesView.as_view(),
        name="mensajes",
    ),
    path(
        "consultas/<int:pk>/cerrar/",
        views.CerrarConsultaView.as_view(),
        name="cerrar",
    ),
]
