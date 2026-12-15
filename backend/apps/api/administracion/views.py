"""Panel del equipo en la app: mismas reglas y datos que ``/panel/``.

Los contadores salen de los ``selectors`` de cada app, los mismos que
usan las tarjetas del panel de la web.
"""
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from django.core.exceptions import ValidationError

from apps.api.permisos import EsEquipo
from apps.catalogo import selectors as catalogo_selectors
from apps.catalogo import services as catalogo_services
from apps.comunidad import selectors as comunidad_selectors
from apps.comunidad import services as comunidad_services
from apps.monitoreo import selectors as monitoreo_selectors

from .serializers import (
    AccionPublicacionSerializer,
    AccionRespuestaSerializer,
    ModeracionHechaSerializer,
    ModeracionSerializer,
    PublicacionCarrerasSerializer,
    PublicarCarrerasSerializer,
    ResumenPanelSerializer,
    RevisionCatalogoSerializer,
)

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


def _filtros(opciones):
    return [
        {"valor": valor, "etiqueta": etiqueta, "cantidad": cantidad}
        for valor, etiqueta, cantidad in opciones
    ]


class CatalogoView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Revisión del catálogo",
        description="Lo mismo que `/panel/`: contadores y carreras en "
                    "borrador o publicadas (25 por página). Un orden "
                    "desconocido usa `recientes` y una página inexistente, "
                    "la más cercana.",
        parameters=[
            OpenApiParameter(
                "estado", str, enum=list(catalogo_selectors.ESTADOS_PANEL),
                description="Sin este parámetro, todas.",
            ),
            OpenApiParameter("q", str, description="Carrera o instituto."),
            OpenApiParameter(
                "incompletas", str, enum=["1"],
                description="`1`: solo las que tienen datos faltantes.",
            ),
            OpenApiParameter(
                "orden", str, enum=list(catalogo_selectors.ORDEN_PANEL),
            ),
            OpenApiParameter("page", int),
        ],
        responses=RevisionCatalogoSerializer,
    )
    def get(self, request):
        parametros = request.query_params
        datos = catalogo_selectors.pagina_revision(
            estado=parametros.get("estado", ""),
            texto=parametros.get("q", ""),
            solo_incompletas=parametros.get("incompletas") == "1",
            orden=parametros.get("orden", ""),
            pagina=parametros.get("page"),
        )
        pagina = datos["pagina"]
        moderacion = comunidad_selectors.resumen_moderacion()
        return Response(RevisionCatalogoSerializer({
            "resumen": {
                **datos["resumen"],
                "listas_para_publicar": datos["listas_para_publicar"],
            },
            "alertas": monitoreo_selectors.resumen_alertas(),
            "moderacion_por_revisar": moderacion["por_revisar"],
            "estados": _filtros(datos["estados"]),
            "ordenes": [
                {"valor": valor, "etiqueta": etiqueta}
                for valor, etiqueta in catalogo_selectors.OPCIONES_ORDEN_PANEL
            ],
            "orden": datos["orden"],
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "carreras": pagina.object_list,
        }).data)


class PublicarCarrerasView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Publicar carreras revisadas",
        description="Las publica y las marca como verificadas hoy; cada "
                    "cambio queda auditado a nombre de la cuenta. Las que "
                    "tienen datos faltantes no se publican y se avisa cuáles "
                    "son. Con una carrera ya publicada, renueva la fecha de "
                    "verificación.",
        request=PublicarCarrerasSerializer,
        responses=PublicacionCarrerasSerializer,
    )
    def post(self, request):
        entrada = PublicarCarrerasSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        mensajes = catalogo_services.publicar_desde_panel(
            entrada.validated_data["carreras"], admin=request.user
        )
        return Response(PublicacionCarrerasSerializer({
            "mensajes": [
                {"nivel": nivel, "texto": texto} for nivel, texto in mensajes
            ],
        }).data)


class ModeracionView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Moderación de la comunidad",
        description="Lo mismo que `/panel/moderacion/`: contadores, "
                    "publicaciones del filtro (15 por página, primero las más "
                    "denunciadas) y respuestas en moderación. Un filtro "
                    "desconocido usa `pendientes` y una página inexistente, "
                    "la más cercana.",
        parameters=[
            OpenApiParameter(
                "filtro", str,
                enum=list(comunidad_selectors.FILTROS_MODERACION),
            ),
            OpenApiParameter("page", int),
        ],
        responses=ModeracionSerializer,
    )
    def get(self, request):
        datos = comunidad_selectors.pagina_moderacion(
            request.query_params.get("filtro", ""),
            request.query_params.get("page"),
        )
        pagina = datos["pagina"]
        return Response(ModeracionSerializer({
            "resumen": datos["resumen"],
            "filtro": datos["filtro"],
            "filtros": _filtros(datos["filtros"]),
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "publicaciones": pagina.object_list,
            "respuestas": datos["respuestas"],
        }).data)


RESPUESTAS_MODERAR = {
    200: ModeracionHechaSerializer,
    400: OpenApiResponse(description="La acción no es válida."),
    404: OpenApiResponse(description="El elemento ya no existe."),
}


class _ModerarView(_EquipoView):
    """Aplica una acción con el mismo servicio que la web."""

    objeto = None

    def moderar(self, request, pk):
        accion = request.data.get("accion") if hasattr(
            request.data, "get") else None
        try:
            mensaje = comunidad_services.moderar(
                self.objeto, pk, str(accion or ""), admin=request.user
            )
        except ValidationError as error:
            return Response({"detail": error.message},
                            status=status.HTTP_400_BAD_REQUEST)
        if mensaje is None:
            raise NotFound(comunidad_services.ELEMENTO_INEXISTENTE)
        return Response(ModeracionHechaSerializer({"mensaje": mensaje}).data)


class ModerarPublicacionView(_ModerarView):
    objeto = "publicacion"

    @extend_schema(
        tags=ETIQUETA,
        summary="Moderar una publicación",
        description="Publicar, rechazar u ocultar deja atendidas sus "
                    "denuncias. `eliminar` borra también sus respuestas, "
                    "votos y denuncias, y no se puede deshacer.",
        request=AccionPublicacionSerializer,
        responses=RESPUESTAS_MODERAR,
    )
    def post(self, request, pk):
        return self.moderar(request, pk)


class ModerarRespuestaView(_ModerarView):
    objeto = "respuesta"

    @extend_schema(
        tags=ETIQUETA,
        summary="Moderar una respuesta",
        description="`eliminar` no se puede deshacer.",
        request=AccionRespuestaSerializer,
        responses=RESPUESTAS_MODERAR,
    )
    def post(self, request, pk):
        return self.moderar(request, pk)
