"""Comunidad: consultas, reseñas, respuestas, votos y denuncias.

Igual que ``web/views.py`` (comunidad): cualquiera lee, solo con cuenta se
participa, lo nuevo se ve al instante (el control es posterior, con
denuncias) y se vota, responde o denuncia solo lo publicado (lo demás da
404). El autor edita o elimina lo suyo. Las reglas viven en
``apps.comunidad.services``.
"""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status
from rest_framework.exceptions import NotAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse
from django.utils.http import content_disposition_header

from apps.api.permisos import es_equipo
from apps.catalogo import selectors as catalogo_selectors
from apps.comunidad import adjuntos, selectors, services
from apps.comunidad.models import Publicacion, Relacion

from .serializers import (
    AporteEnviadoSerializer,
    DenunciaSerializer,
    EditarPublicacionSerializer,
    EditarRespuestaSerializer,
    FiltrosComunidadSerializer,
    GuardadaSerializer,
    NotificacionLeidaSerializer,
    NotificacionSerializer,
    NuevaDenunciaSerializer,
    NuevaPublicacionSerializer,
    NuevaRespuestaSerializer,
    OpcionesComunidadSerializer,
    PaginaNotificacionesSerializer,
    PaginaPublicacionesSerializer,
    PublicacionSerializer,
    SinLeerSerializer,
    VotoSerializer,
)

ETIQUETA = ["Comunidad"]

PUBLICACION_ENVIADA = "Publicación publicada. Ya la ven todos."
PUBLICACION_EDITADA = "Cambios guardados."
SIN_CAMBIOS = "No hubo cambios."
RESPUESTA_ENVIADA = "Respuesta publicada. Ya la ven todos."
RESPUESTA_EDITADA = "Respuesta actualizada."
DENUNCIA_NUEVA = (
    "Gracias. El equipo revisa las denuncias en un plazo máximo de 72 h."
)
DENUNCIA_REPETIDA = "Ya habías denunciado esta publicación."
RESPUESTA_YA_DENUNCIADA = "Ya habías denunciado esta respuesta."
FALTA_MOTIVO = "Elegí un motivo para denunciar."
INSTITUTO_SIN_OFERTA = "Elegí un instituto con carreras publicadas."
CARRERA_NO_DISPONIBLE = "Elegí una carrera publicada."
# Igual que el sitio: el detalle no pide un largo mínimo.
MINIMO_CARACTERES = 1
# Valor de ``categoria`` que lista las guardadas (como el chip del sitio).
FILTRO_GUARDADAS = "guardadas"
PARSERS_CON_ARCHIVO = [JSONParser, MultiPartParser, FormParser]


def _opciones(pares):
    return [{"valor": str(v), "etiqueta": e} for v, e in pares]


def _errores(error):
    """``ValidationError`` de un servicio → cuerpo de un 400 de DRF."""
    if hasattr(error, "error_dict"):
        return error.message_dict
    return {"detail": " ".join(error.messages)}


def _400(errores):
    return Response(errores, status=status.HTTP_400_BAD_REQUEST)


def _publicacion_o_404(pk):
    publicacion = selectors.publicacion_visible(pk)
    if publicacion is None:
        raise Http404("Publicación no disponible.")
    return publicacion


def _contexto(request, publicaciones):
    """Lo que el serializer necesita saber de quien pide."""
    return {
        "request": request,
        "usuario": request.user,
        **selectors.marcas(publicaciones),
    }


def _serializar(request, pk):
    """La publicación al día (votos y respuestas), como en la lista."""
    actual = selectors.publicacion_para_mostrar(request.user, pk)
    return PublicacionSerializer(
        actual, context=_contexto(request, [actual])
    ).data


def _aporte(request, mensaje, pk, codigo=status.HTTP_200_OK):
    return Response(
        {"mensaje": mensaje, "publicacion": _serializar(request, pk)},
        status=codigo,
    )


def _adjunto(archivo):
    """El archivo procesado, o None. ``ValidationError`` si no sirve."""
    if not archivo:
        return None
    try:
        return adjuntos.procesar(archivo)
    except ValidationError as error:
        raise ValidationError({"adjunto": error.messages}) from error


def _vinculos(datos):
    """Instituto y carrera elegidos, con las mismas reglas del sitio."""
    instituto_id, carrera_id = datos["instituto_id"], datos["carrera_id"]
    if datos["tipo"] == Publicacion.Tipo.RESENA:
        instituto = None
        if instituto_id is not None:
            instituto = catalogo_selectors.institutos_para_resenas().filter(
                pk=instituto_id
            ).first()
        return instituto, None
    errores = {}
    instituto = carrera = None
    if instituto_id is not None:
        instituto = catalogo_selectors.institutos_con_oferta().filter(
            pk=instituto_id
        ).first()
        if instituto is None:
            errores["instituto"] = INSTITUTO_SIN_OFERTA
    if carrera_id is not None:
        carrera = catalogo_selectors.carreras_para_consultas().filter(
            pk=carrera_id
        ).first()
        if carrera is None:
            errores["carrera"] = CARRERA_NO_DISPONIBLE
    if errores:
        raise ValidationError(errores)
    return instituto, carrera


def _motivo(datos):
    """Motivo de la lista y su detalle, como el diálogo del sitio."""
    motivo, detalle = datos["motivo"], datos["detalle"].strip()
    if motivo not in services.MOTIVOS_DENUNCIA:
        return ""
    return f"{motivo}: {detalle}" if detalle else motivo


class PaginacionComunidad(PageNumberPagination):
    page_size = selectors.POR_PAGINA


class PublicacionesView(APIView):
    parser_classes = PARSERS_CON_ARCHIVO

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [AllowAny()]

    @extend_schema(
        tags=ETIQUETA,
        summary="Publicaciones de la comunidad",
        description="10 por página. Para quien tiene sesión, también "
                    "sus publicaciones y respuestas en moderación. Con "
                    "`categoria=guardadas`, solo las que guardó (401 sin "
                    "sesión).",
        parameters=[
            OpenApiParameter("q", str, description="Texto a buscar."),
            OpenApiParameter(
                "categoria", str,
                description="Una categoría de consulta, `resenas` o "
                            "`guardadas`.",
            ),
            OpenApiParameter(
                "orden", str, enum=list(selectors.ORDENES),
            ),
            OpenApiParameter(
                "publicacion", int,
                description="Solo esa publicación (al abrir una "
                            "notificación).",
            ),
            OpenApiParameter("page", int),
        ],
        responses=PaginaPublicacionesSerializer,
    )
    def get(self, request):
        filtros = FiltrosComunidadSerializer(data=request.query_params)
        filtros.is_valid(raise_exception=True)
        datos = filtros.validated_data
        guardadas = datos["categoria"] == FILTRO_GUARDADAS
        if guardadas and not request.user.is_authenticated:
            raise NotAuthenticated()
        consulta = selectors.publicaciones(
            request.user,
            categoria="" if guardadas else datos["categoria"],
            texto=datos["q"], orden=datos["orden"],
            solo_guardadas=guardadas, publicacion=datos["publicacion"],
        )
        paginador = PaginacionComunidad()
        pagina = paginador.paginate_queryset(consulta, request, view=self)
        return paginador.get_paginated_response(
            PublicacionSerializer(
                pagina, many=True, context=_contexto(request, pagina)
            ).data
        )

    @extend_schema(
        tags=ETIQUETA,
        summary="Crear consulta o reseña",
        description="Se publica al instante, como en el sitio. JSON, o "
                    "multipart si lleva `adjunto`. 400 con un mensaje por "
                    "campo (`titulo`, `texto`, `categoria`, `instituto`, "
                    "`carrera`, `puntaje`, `relacion`, `normas`, "
                    "`adjunto`).",
        request={
            "application/json": NuevaPublicacionSerializer,
            "multipart/form-data": NuevaPublicacionSerializer,
        },
        responses={201: AporteEnviadoSerializer},
    )
    def post(self, request):
        entrada = NuevaPublicacionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        try:
            instituto, carrera = _vinculos(datos)
            publicacion = services.crear_publicacion(
                request.user,
                tipo=datos["tipo"],
                titulo=datos["titulo"],
                texto=datos["texto"],
                relacion=datos["relacion"],
                categoria=datos["categoria"],
                instituto=instituto,
                carrera=carrera,
                puntaje=datos["puntaje"],
                adjunto=_adjunto(datos["adjunto"]),
                publicar=True,
                minimo_texto=MINIMO_CARACTERES,
            )
        except ValidationError as error:
            return _400(_errores(error))
        return _aporte(request, PUBLICACION_ENVIADA, publicacion.pk,
                       status.HTTP_201_CREATED)


class PublicacionView(APIView):
    """La publicación propia: editarla o eliminarla."""

    permission_classes = [IsAuthenticated]
    parser_classes = PARSERS_CON_ARCHIVO

    def _propia(self, request, pk):
        """Las ajenas dan 404, como en el sitio."""
        publicacion = selectors.publicacion_propia(request.user, pk)
        if publicacion is None:
            raise Http404("Publicación no disponible.")
        return publicacion

    @extend_schema(
        tags=ETIQUETA,
        summary="Editar mi publicación",
        description="Solo su autor. Lo que no se manda queda igual; los "
                    "cambios se ven al instante. Multipart para cambiar "
                    "el `adjunto`. 400 por campo; 404 si no es propia.",
        request={
            "application/json": EditarPublicacionSerializer,
            "multipart/form-data": EditarPublicacionSerializer,
        },
        responses={200: AporteEnviadoSerializer},
    )
    def patch(self, request, pk):
        publicacion = self._propia(request, pk)
        entrada = EditarPublicacionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        try:
            cambio = services.editar_publicacion(
                publicacion, request.user,
                titulo=datos.get("titulo", publicacion.titulo),
                texto=datos.get("texto", publicacion.texto),
                categoria=datos.get("categoria", publicacion.categoria),
                adjunto=_adjunto(datos["adjunto"]),
                quitar_adjunto=datos["quitar_adjunto"],
            )
        except ValidationError as error:
            return _400(_errores(error))
        return _aporte(
            request, PUBLICACION_EDITADA if cambio else SIN_CAMBIOS, pk
        )

    @extend_schema(
        tags=ETIQUETA,
        summary="Eliminar mi publicación",
        description="Solo su autor; se borra con sus respuestas, votos y "
                    "adjunto. 404 si no es propia.",
        request=None,
        responses={204: None},
    )
    def delete(self, request, pk):
        services.eliminar_propia(self._propia(request, pk), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class OpcionesComunidadView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=ETIQUETA,
        summary="Opciones de la comunidad",
        description="Chips, órdenes, opciones del formulario, institutos "
                    "y carreras para vincular, temas populares y motivos "
                    "de denuncia.",
        responses=OpcionesComunidadSerializer,
    )
    def get(self, request):
        listas = catalogo_selectors.opciones_comunidad()
        datos = {
            "categorias": _opciones(selectors.CATEGORIAS),
            "categorias_consulta": _opciones(
                Publicacion.Categoria.choices
            ),
            "ordenes": _opciones(selectors.ETIQUETAS_ORDEN),
            "tipos": _opciones(Publicacion.Tipo.choices),
            "relaciones": _opciones(Relacion.choices),
            "institutos": listas["institutos"],
            "institutos_consulta": listas["con_oferta"],
            "carreras_consulta": listas["carreras"],
            "temas_populares": selectors.TEMAS_POPULARES,
            "minimo_caracteres": MINIMO_CARACTERES,
            "motivos_denuncia": services.MOTIVOS_DENUNCIA,
            "filtro_guardadas": FILTRO_GUARDADAS,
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


class AdjuntoView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=ETIQUETA,
        summary="Archivo adjunto de una publicación",
        description="La imagen (WebP) o el PDF, si la publicación está a la "
                    "vista de quien pide; si no, 404.",
        responses={(200, "application/octet-stream"): OpenApiTypes.BINARY,
                   404: OpenApiResponse(description="No disponible.")},
    )
    def get(self, request, pk):
        adjunto = selectors.adjunto_visible(
            pk, request.user, es_equipo=es_equipo(request.user)
        )
        if adjunto is None:
            raise Http404("Archivo no disponible.")
        respuesta = HttpResponse(bytes(adjunto.contenido),
                                 content_type=adjunto.tipo_contenido)
        respuesta["Content-Disposition"] = content_disposition_header(
            False, adjunto.nombre
        )
        respuesta["Cache-Control"] = "private, max-age=3600"
        respuesta["X-Content-Type-Options"] = "nosniff"
        return respuesta


class PaginacionNotificaciones(PageNumberPagination):
    page_size = 20


def _sin_leer(usuario):
    return selectors.notificaciones_sin_leer(usuario)


class NotificacionesView(APIView):
    """Como ``/comunidad/notificaciones/`` del sitio: solo las propias."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Notificaciones de la comunidad",
        description="Respuestas de otras personas a publicaciones propias, "
                    "la más nueva primero, 20 por página. Las respuestas "
                    "ocultas por el equipo no aparecen.",
        parameters=[OpenApiParameter("page", int)],
        responses=PaginaNotificacionesSerializer,
    )
    def get(self, request):
        paginador = PaginacionNotificaciones()
        pagina = paginador.paginate_queryset(
            selectors.notificaciones(request.user), request, view=self
        )
        return paginador.get_paginated_response(
            NotificacionSerializer(pagina, many=True).data
        )


class NotificacionesSinLeerView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Notificaciones sin leer",
        description="El mismo número llega en `perfil/` como "
                    "`comunidad_sin_leer`.",
        responses=SinLeerSerializer,
    )
    def get(self, request):
        return Response({"sin_leer": _sin_leer(request.user)})


class NotificacionLeidaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Marcar una notificación como leída",
        description="Al abrirla. También marca las otras de esa "
                    "publicación. 404 si no es propia o ya no está a la "
                    "vista.",
        request=None,
        responses={200: NotificacionLeidaSerializer, 404: OpenApiResponse(
            description="No es propia o ya no está a la vista.")},
    )
    def post(self, request, pk):
        notificacion = services.marcar_notificacion_leida(request.user, pk)
        if notificacion is None:
            raise Http404("Notificación no disponible.")
        return Response({
            "publicacion_id": notificacion.publicacion_id,
            "sin_leer": _sin_leer(request.user),
        })


class NotificacionesLeidasView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Marcar todas las notificaciones como leídas",
        request=None,
        responses=SinLeerSerializer,
    )
    def post(self, request):
        services.marcar_notificaciones_leidas(request.user)
        return Response({"sin_leer": _sin_leer(request.user)})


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


class GuardadaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Guardar una publicación (o quitarla de guardadas)",
        description="Privado: nadie más lo ve. Se guarda lo que está a la "
                    "vista (lo publicado y lo propio en moderación).",
        request=None,
        responses={200: GuardadaSerializer, 404: OpenApiResponse(
            description="La publicación no está a la vista.")},
    )
    def post(self, request, pk):
        publicacion = selectors.publicacion_para_guardar(request.user, pk)
        if publicacion is None:
            raise Http404("Publicación no disponible.")
        guardada = services.alternar_guardada(publicacion, request.user)
        return Response(GuardadaSerializer({"guardada": guardada}).data)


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
            return _400(_errores(error))
        return _aporte(request, RESPUESTA_ENVIADA, publicacion.pk,
                       status.HTTP_201_CREATED)


class RespuestaView(APIView):
    """La respuesta propia: editarla o eliminarla."""

    permission_classes = [IsAuthenticated]

    def _propia(self, request, pk):
        respuesta = selectors.respuesta_propia(request.user, pk)
        if respuesta is None:
            raise Http404("Respuesta no disponible.")
        return respuesta

    @extend_schema(
        tags=ETIQUETA,
        summary="Editar mi respuesta",
        description="Solo su autor. El estado no cambia. 400 `{texto}`; "
                    "404 si no es propia.",
        request=EditarRespuestaSerializer,
        responses={200: AporteEnviadoSerializer},
    )
    def patch(self, request, pk):
        respuesta = self._propia(request, pk)
        entrada = EditarRespuestaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            services.editar_respuesta(
                respuesta, request.user,
                texto=entrada.validated_data["texto"],
            )
        except ValidationError as error:
            return _400(_errores(error))
        return _aporte(request, RESPUESTA_EDITADA, respuesta.publicacion_id)

    @extend_schema(
        tags=ETIQUETA,
        summary="Eliminar mi respuesta",
        description="Solo su autor. 404 si no es propia.",
        request=None,
        responses={204: None},
    )
    def delete(self, request, pk):
        services.eliminar_respuesta_propia(
            self._propia(request, pk), request.user
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class DenunciaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Denunciar una publicación",
        description="Una por persona. `motivo` (uno de `motivos_denuncia`) "
                    "y `detalle` son opcionales acá, para no romper "
                    "versiones viejas de la app. Con 3 denuncias sin "
                    "revisar, la publicación se oculta hasta que la revise "
                    "el equipo.",
        request=NuevaDenunciaSerializer,
        responses={200: DenunciaSerializer, 404: OpenApiResponse(
            description="La publicación no está publicada.")},
    )
    def post(self, request, pk):
        publicacion = _publicacion_o_404(pk)
        entrada = NuevaDenunciaSerializer(
            data=request.data if hasattr(request.data, "get") else {}
        )
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        # Un motivo libre de versiones viejas se guarda tal cual.
        motivo = _motivo(datos) or datos["motivo"]
        nueva = services.denunciar(publicacion, request.user, motivo=motivo)
        return Response(DenunciaSerializer({
            "nueva": nueva,
            "mensaje": DENUNCIA_NUEVA if nueva else DENUNCIA_REPETIDA,
        }).data)


class DenunciaRespuestaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Denunciar una respuesta",
        description="Una por persona; no la propia. `motivo` es "
                    "obligatorio (uno de `motivos_denuncia`) y `detalle`, "
                    "opcional. Con 3 denuncias sin revisar vuelve a "
                    "moderación hasta que la revise el equipo. 400 "
                    "`{motivo}`; 404 si no está publicada o es propia.",
        request=NuevaDenunciaSerializer,
        responses={200: DenunciaSerializer},
    )
    def post(self, request, pk):
        respuesta = selectors.respuesta_para_denunciar(request.user, pk)
        if respuesta is None:
            raise Http404("Respuesta no disponible.")
        entrada = NuevaDenunciaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        motivo = _motivo(entrada.validated_data)
        if not motivo:
            return _400({"motivo": [FALTA_MOTIVO]})
        nueva = services.denunciar_respuesta(
            respuesta, request.user, motivo=motivo
        )
        return Response(DenunciaSerializer({
            "nueva": nueva,
            "mensaje": DENUNCIA_NUEVA if nueva else RESPUESTA_YA_DENUNCIADA,
        }).data)
