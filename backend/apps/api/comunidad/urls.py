"""Rutas de la comunidad: /api/v1/comunidad/"""
from django.urls import path

from . import views

app_name = "comunidad"

urlpatterns = [
    path("publicaciones/", views.PublicacionesView.as_view(),
         name="publicaciones"),
    path("opciones/", views.OpcionesComunidadView.as_view(),
         name="opciones"),
    path("autores/<int:pk>/foto/", views.FotoAutorView.as_view(),
         name="foto_autor"),
    path("publicaciones/<int:pk>/voto/", views.VotoView.as_view(),
         name="voto"),
    path("publicaciones/<int:pk>/respuestas/",
         views.RespuestasView.as_view(), name="respuestas"),
    path("publicaciones/<int:pk>/denuncia/", views.DenunciaView.as_view(),
         name="denuncia"),
]
