"""Rutas del perfil: /api/v1/perfil/"""
from django.urls import path

from . import views

app_name = "perfil"

urlpatterns = [
    path("", views.PerfilView.as_view(), name="detalle"),
]
