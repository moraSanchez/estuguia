"""Comunidad: consultas, reseñas, respuestas, votos y denuncias.

Igual que ``web/views.py`` (comunidad): cualquiera lee, solo con cuenta se
participa, todo aporte pasa por moderación y se vota, responde o denuncia
solo lo publicado (lo demás da 404). Las reglas viven en
``apps.comunidad.services``.
"""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse

from apps.catalogo import selectors as catalogo_selectors
from apps.comunidad import selectors, services
from apps.comunidad.models import Publicacion, Relacion

from .serializers import (
    AporteEnviadoSerializer,
    DenunciaSerializer,
    FiltrosComunidadSerializer,
    NuevaPublicacionSerializer,
    NuevaRespuestaSerializer,
    OpcionesComunidadSerializer,
    PaginaPublicacionesSerializer,
    PublicacionSerializer,
    VotoSerializer,
)

ETIQUETA = ["Comunidad"]

PUBLICACION_ENVIADA = (
    "Publicación enviada. Se verá para todos después de la moderación "
    "(hasta 72 h)."
)
RESPUESTA_ENVIADA = "Respuesta publicada. Ya la ven todos."
DENUNCIA_NUEVA = (
    "Gracias. El equipo revisa las denuncias en un plazo máximo de 72 h."
)
# La app lo muestra en su formulario; el sitio ya no pide un mínimo.
MINIMO_CARACTERES = 20
DENUNCIA_REPETIDA = "Ya habías denunciado esta publicación."


def _opciones(pares):
    return [{"valor": str(v), "etiqueta": e} for v, e in pares]


def _errores(error):
    """``ValidationError`` de un servicio → cuerpo de un 400 de DRF."""
    if hasattr(error, "error_dict"):
        return error.message_dict
    return {"detail": " ".join(error.messages)}


def _publicacion_o_404(pk):
    publicacion = selectors.publicacion_visible(pk)
    if publicacion is None:
        raise Http404("Publicación no disponible.")
    return publicacion


def _serializar(request, publicacion):
    """La publicación al día (votos y respuestas), como en la lista."""
    actual = selectors.publicacion_para_mostrar(request.user, publicacion.pk)
    contexto = {
        "request": request,
        "usuario": request.user,
        "votadas": selectors.ids_votados(request.user, [publicacion.pk]),
    }
    return PublicacionSerializer(actual, context=contexto).data


class PaginacionComunidad(PageNumberPagination):
    page_size = selectors.POR_PAGINA


class PublicacionesView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [AllowAny()]

    @extend_schema(
        tags=ETIQUETA,
        summary="Publicaciones de la comunidad",
        description="10 por página. Para quien tiene sesión, también "
                    "sus publicaciones y respuestas en moderación.",
        parameters=[
            OpenApiParameter("q", str, description="Texto a buscar."),
            OpenApiParameter(
                "categoria", str,
                description="Una categoría de consulta o `resenas`.",
            ),
            OpenApiParameter(
                "orden", str, enum=list(selectors.ORDENES),
            ),
            OpenApiParameter("page", int),
        ],
        responses=PaginaPublicacionesSerializer,
    )
    def get(self, request):
        filtros = FiltrosComunidadSerializer(data=request.query_params)
        filtros.is_valid(raise_exception=True)
        datos = filtros.validated_data
        consulta = selectors.publicaciones(
            request.user, categoria=datos["categoria"], texto=datos["q"],
            orden=datos["orden"],
        )
        paginador = PaginacionComunidad()
        pagina = paginador.paginate_queryset(consulta, request, view=self)
        contexto = {
            "request": request,
            "usuario": request.user,
            "votadas": selectors.ids_votados(
                request.user, [p.pk for p in pagina]
            ),
        }
        return paginador.get_paginated_response(
            PublicacionSerializer(pagina, many=True, context=contexto).data
        )

    @extend_schema(
        tags=ETIQUETA,
        summary="Crear consulta o reseña",
        description="Queda en moderación. 400 con un mensaje por campo "
                    "(`titulo`, `texto`, `categoria`, `instituto`, "
                    "`puntaje`, `relacion`, `normas`).",
        request=NuevaPublicacionSerializer,
        responses={201: AporteEnviadoSerializer},
    )
    def post(self, request):
        entrada = NuevaPublicacionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        instituto = None
        # En las consultas la app no elige instituto: si llega, se ignora.
        if (datos["tipo"] == Publicacion.Tipo.RESENA
                and datos["instituto_id"] is not None):
            instituto = catalogo_selectors.institutos_para_resenas().filter(
                pk=datos["instituto_id"]
            ).first()
        try:
            publicacion = services.crear_publicacion(
                request.user,
                tipo=datos["tipo"],
                titulo=datos["titulo"],
                texto=datos["texto"],
                relacion=datos["relacion"],
                categoria=datos["categoria"],
                instituto=instituto,
                puntaje=datos["puntaje"],
                minimo_texto=MINIMO_CARACTERES,
            )
        except ValidationError as error:
            return Response(_errores(error),
                            status=status.HTTP_400_BAD_REQUEST)
        datos_salida = {
            "mensaje": PUBLICACION_ENVIADA,
            "publicacion": _serializar(request, publicacion),
        }
        return Response(datos_salida, status=status.HTTP_201_CREATED)


class OpcionesComunidadView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=ETIQUETA,
        summary="Opciones de la comunidad",
        description="Chips, órdenes, opciones del formulario, institutos "
                    "para reseñar y temas populares.",
        responses=OpcionesComunidadSerializer,
    )
    def get(self, request):
        datos = {
            "categorias": _opciones(selectors.CATEGORIAS),
            "categorias_consulta": _opciones(
                Publicacion.Categoria.choices
            ),
            "ordenes": _opciones(selectors.ETIQUETAS_ORDEN),
            "tipos": _opciones(Publicacion.Tipo.choices),
            "relaciones": _opciones(Relacion.choices),
            "institutos": catalogo_selectors.institutos_para_resenas(),
            "temas_populares": selectors.TEMAS_POPULARES,
            "minimo_caracteres": MINIMO_CARACTERES,
        }
        return Response(OpcionesComunidadSerializer(datos).data)


class FotoAutorView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=ETIQUETA,
        summary="Foto de perfil de un autor",
        description="WebP de 256 × 256. Solo de quien tiene algún aporte "
                    "publicado (o la propia); si no, 404.",
        responses={(200, "image/webp"): OpenApiTypes.BINARY,
                   404: OpenApiResponse(description="Sin foto a la vista.")},
    )
    def get(self, request, pk):
        foto = selectors.foto_de_autor(pk, request.user)
        if foto is None:
            raise Http404("Sin foto de perfil.")
        respuesta = HttpResponse(bytes(foto.imagen),
                                 content_type=foto.tipo_contenido)
        respuesta["Cache-Control"] = "private, max-age=86400"
        respuesta["X-Content-Type-Options"] = "nosniff"
        return respuesta


class VotoView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Votar como útil (o quitar el voto)",
        request=None,
        responses={200: VotoSerializer, 404: OpenApiResponse(
            description="La publicación no está publicada.")},
    )
    def post(self, request, pk):
        publicacion = _publicacion_o_404(pk)
        votada = services.alternar_voto(publicacion, request.user)
        return Response(VotoSerializer({
            "votada": votada,
            "cantidad_votos": publicacion.votos.count(),
        }).data)


class RespuestasView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Responder una publicación",
        description="Se publica al instante, como en el sitio. "
                    "400 `{texto}` o `{relacion}`.",
        request=NuevaRespuestaSerializer,
        responses={201: AporteEnviadoSerializer, 404: OpenApiResponse(
            description="La publicación no está publicada.")},
    )
    def post(self, request, pk):
        publicacion = _publicacion_o_404(pk)
        entrada = NuevaRespuestaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            services.responder(
                publicacion, request.user,
                texto=entrada.validated_data["texto"],
                relacion=entrada.validated_data["relacion"],
            )
        except ValidationError as error:
            return Response(_errores(error),
                            status=status.HTTP_400_BAD_REQUEST)
        datos = {
            "mensaje": RESPUESTA_ENVIADA,
            "publicacion": _serializar(request, publicacion),
        }
        return Response(datos, status=status.HTTP_201_CREATED)


class DenunciaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Denunciar una publicación",
        description="Una por persona. Con 3 denuncias sin revisar, la "
                    "publicación se oculta hasta que la revise el equipo.",
        request=None,
        responses={200: DenunciaSerializer, 404: OpenApiResponse(
            description="La publicación no está publicada.")},
    )
    def post(self, request, pk):
        publicacion = _publicacion_o_404(pk)
        nueva = services.denunciar(
            publicacion, request.user,
            motivo=str(request.data.get("motivo", ""))
            if hasattr(request.data, "get") else "",
        )
        return Response(DenunciaSerializer({
            "nueva": nueva,
            "mensaje": DENUNCIA_NUEVA if nueva else DENUNCIA_REPETIDA,
        }).data)
