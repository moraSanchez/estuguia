"""Rutas del panel del equipo: /api/v1/admin/"""
from django.urls import path

from . import views

app_name = "administracion"

urlpatterns = [
    path("resumen/", views.ResumenView.as_view(), name="resumen"),
]
