"""Perfil del usuario logueado: GET para verlo, PATCH para editarlo."""
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .serializers import PerfilSerializer

ETIQUETA = ["Perfil"]


@extend_schema_view(
    get=extend_schema(tags=ETIQUETA, summary="Ver mi perfil"),
    patch=extend_schema(
        tags=ETIQUETA,
        summary="Editar mi perfil",
        description="Nombre, zona (localidad) y áreas de interés (RF03).",
    ),
)
class PerfilView(generics.RetrieveUpdateAPIView):
    serializer_class = PerfilSerializer
    permission_classes = [IsAuthenticated]
    # Solo PATCH: los cambios son parciales (no hace falta mandar todo).
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user
