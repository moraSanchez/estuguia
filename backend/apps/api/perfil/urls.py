"""Rutas del perfil: /api/v1/perfil/"""
from django.urls import path

from . import views

app_name = "perfil"

urlpatterns = [
    path("", views.PerfilView.as_view(), name="detalle"),
    path("opciones/", views.OpcionesPerfilView.as_view(), name="opciones"),
    path("foto/", views.FotoView.as_view(), name="foto"),
    path("contrasena/", views.ContrasenaView.as_view(), name="contrasena"),
    path("mis-datos/", views.MisDatosView.as_view(), name="mis_datos"),
    path("eliminar-cuenta/", views.EliminarCuentaView.as_view(),
         name="eliminar_cuenta"),
]
