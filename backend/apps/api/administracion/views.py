"""Panel del equipo en la app: mismas reglas y datos que ``/panel/``.

Los contadores salen de los ``selectors`` de cada app, los mismos que
usan las tarjetas del panel de la web.
"""
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.api.permisos import EsEquipo
from apps.catalogo import selectors as catalogo_selectors
from apps.comunidad import selectors as comunidad_selectors
from apps.monitoreo import selectors as monitoreo_selectors

from .serializers import ResumenPanelSerializer

ETIQUETA = ["Administración"]


class _EquipoView(APIView):
    permission_classes = [EsEquipo]


class ResumenView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Resumen del panel",
        description="Contadores de las tarjetas del panel. Solo para el "
                    "equipo (`es_equipo`): 401 sin sesión y 403 con otra "
                    "cuenta.",
        responses=ResumenPanelSerializer,
    )
    def get(self, request):
        catalogo = catalogo_selectors.resumen_catalogo()
        catalogo["listas_para_publicar"] = (
            catalogo["borradores"] - catalogo["incompletas"]
        )
        datos = {
            "catalogo": catalogo,
            "alertas": monitoreo_selectors.resumen_alertas(),
            "moderacion": comunidad_selectors.resumen_moderacion(),
        }
        return Response(ResumenPanelSerializer(datos).data)
