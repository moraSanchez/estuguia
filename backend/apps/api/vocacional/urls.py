"""Rutas del test vocacional: /api/v1/test/."""
from django.urls import path

from . import views

app_name = "test"

urlpatterns = [
    path("cuestionario/", views.CuestionarioView.as_view(),
         name="cuestionario"),
    path("resultado/", views.ResponderView.as_view(), name="responder"),
    path("resultado/regenerar/", views.RegenerarInvitadaView.as_view(),
         name="regenerar_invitada"),
    path("resultados/", views.HistorialView.as_view(), name="historial"),
    path("resultados/<int:pk>/", views.ResultadoView.as_view(),
         name="resultado"),
    path("resultados/<int:pk>/regenerar/", views.RegenerarView.as_view(),
         name="regenerar"),
]
