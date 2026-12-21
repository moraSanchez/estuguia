"""Rutas de la comunidad: /api/v1/comunidad/"""
from django.urls import path

from . import views

app_name = "comunidad"

urlpatterns = [
    path("publicaciones/", views.PublicacionesView.as_view(),
         name="publicaciones"),
    path("opciones/", views.OpcionesComunidadView.as_view(),
         name="opciones"),
    path("notificaciones/", views.NotificacionesView.as_view(),
         name="notificaciones"),
    path("notificaciones/sin-leer/",
         views.NotificacionesSinLeerView.as_view(),
         name="notificaciones_sin_leer"),
    path("notificaciones/leidas/",
         views.NotificacionesLeidasView.as_view(),
         name="notificaciones_leidas"),
    path("notificaciones/<int:pk>/leida/",
         views.NotificacionLeidaView.as_view(),
         name="notificacion_leida"),
    path("autores/<int:pk>/foto/", views.FotoAutorView.as_view(),
         name="foto_autor"),
    path("adjuntos/<int:pk>/", views.AdjuntoView.as_view(),
         name="adjunto"),
    path("publicaciones/<int:pk>/", views.PublicacionView.as_view(),
         name="publicacion"),
    path("publicaciones/<int:pk>/voto/", views.VotoView.as_view(),
         name="voto"),
    path("publicaciones/<int:pk>/guardada/", views.GuardadaView.as_view(),
         name="guardada"),
    path("publicaciones/<int:pk>/respuestas/",
         views.RespuestasView.as_view(), name="respuestas"),
    path("publicaciones/<int:pk>/denuncia/", views.DenunciaView.as_view(),
         name="denuncia"),
    path("respuestas/<int:pk>/", views.RespuestaView.as_view(),
         name="respuesta"),
    path("respuestas/<int:pk>/denuncia/",
         views.DenunciaRespuestaView.as_view(), name="denuncia_respuesta"),
]
