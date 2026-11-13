"""Rutas del catálogo: /api/v1/catalogo/..."""
from rest_framework.routers import SimpleRouter

from . import views

app_name = "catalogo"

router = SimpleRouter()
router.register("localidades", views.LocalidadViewSet, basename="localidad")
router.register("areas", views.AreaEstudioViewSet, basename="area")
router.register("carreras", views.CarreraViewSet, basename="carrera")
router.register("institutos", views.InstitutoViewSet, basename="instituto")

urlpatterns = router.urls
