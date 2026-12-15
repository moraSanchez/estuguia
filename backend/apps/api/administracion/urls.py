"""Rutas del panel del equipo: /api/v1/admin/"""
from django.urls import path

from . import views

app_name = "administracion"

urlpatterns = [
    path("resumen/", views.ResumenView.as_view(), name="resumen"),
    path("catalogo/", views.CatalogoView.as_view(), name="catalogo"),
    path(
        "catalogo/publicar/",
        views.PublicarCarrerasView.as_view(),
        name="publicar-carreras",
    ),
    path(
        "carreras/opciones/",
        views.OpcionesEditorView.as_view(),
        name="opciones-carrera",
    ),
    path("carreras/<int:pk>/", views.CarreraView.as_view(), name="carrera"),
    path(
        "carreras/<int:pk>/baja/",
        views.BajaCarreraView.as_view(),
        name="baja-carrera",
    ),
    path("moderacion/", views.ModeracionView.as_view(), name="moderacion"),
    path(
        "moderacion/publicaciones/<int:pk>/",
        views.ModerarPublicacionView.as_view(),
        name="moderar-publicacion",
    ),
    path(
        "moderacion/respuestas/<int:pk>/",
        views.ModerarRespuestaView.as_view(),
        name="moderar-respuesta",
    ),
    path("monitoreo/", views.MonitoreoView.as_view(), name="monitoreo"),
    path(
        "monitoreo/alertas/<int:pk>/",
        views.CerrarAlertaView.as_view(),
        name="cerrar-alerta",
    ),
]
