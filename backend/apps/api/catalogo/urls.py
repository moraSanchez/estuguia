"""Rutas del catálogo: /api/v1/catalogo/..."""
from rest_framework.routers import SimpleRouter

from django.urls import path

from . import views

app_name = "catalogo"

router = SimpleRouter()
router.register("localidades", views.LocalidadViewSet, basename="localidad")
router.register("areas", views.AreaEstudioViewSet, basename="area")
router.register("carreras", views.CarreraViewSet, basename="carrera")
router.register("institutos", views.InstitutoViewSet, basename="instituto")

urlpatterns = [
    path("inicio/", views.InicioView.as_view(), name="inicio"),
    path("filtros/", views.FiltrosView.as_view(), name="filtros"),
    path("tendencias/", views.TendenciasView.as_view(), name="tendencias"),
    *router.urls,
]
