"""Vistas públicas del catálogo (RF04, RF05, RF09, RF10, RF13, CU03, CU04).

No requieren sesión: la búsqueda y las fichas se pueden usar sin
registrarse. Solo se muestran carreras en estado ``publicada``; los
institutos aparecen si tienen al menos una carrera publicada.

Igual que el sitio web: registran la búsqueda y la vista de las fichas
(estadísticas), marcan las insignias de popularidad y suman a la ficha
los datos de la persona logueada (favorito y solicitud de información).
Guardar una carrera y pedir información sí requieren sesión.
"""
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.conf import settings
from django.db.models import Count, Prefetch, Q

from apps.catalogo import selectors as catalogo_selectors
from apps.catalogo.models import (
    AreaEstudio,
    Carrera,
    Instituto,
    Localidad,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)
from apps.estadisticas import selectors as estadisticas_selectors
from apps.estadisticas import services as estadisticas_services
from apps.interacciones import selectors as interacciones_selectors
from apps.interacciones import services as interacciones_services

from .filtros import (
    OPCIONES_ORDEN,
    CarreraFiltroSerializer,
    InstitutoFiltroSerializer,
    filtrar_carreras,
    filtrar_institutos,
    grupos_de_filtros,
)
from .serializers import (
    AreaConCantidadSerializer,
    AreaEstudioSerializer,
    CarreraBreveSerializer,
    CarreraFichaSerializer,
    CarreraListaSerializer,
    FavoritoEstadoSerializer,
    FiltrosSerializer,
    InicioSerializer,
    InstitutoFichaSerializer,
    InstitutoListaSerializer,
    LeadResumenSerializer,
    LocalidadSerializer,
    SolicitudCreadaSerializer,
    SolicitudInformacionSerializer,
    TendenciasSerializer,
)

ETIQUETA = ["Catálogo"]
PUBLICADA = Carrera.Estado.PUBLICADA

# Como el buscador web: 12 carreras por página.
CARRERAS_POR_PAGINA = 12
# Cantidades de las listas de popularidad (iguales a las de la web).
POPULARES_INICIO = 4
TENDENCIA_BUSCADOR = 5
AREAS_INICIO = 6


class PaginacionCarreras(PageNumberPagination):
    page_size = CARRERAS_POR_PAGINA
    page_size_query_param = "page_size"
    max_page_size = 50


def _opciones(pares):
    return [
        {"valor": valor, "etiqueta": etiqueta} for valor, etiqueta in pares
    ]


class _CatalogoViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]

    def _filtros(self, serializer_class):
        filtros = serializer_class(data=self.request.query_params)
        filtros.is_valid(raise_exception=True)
        return filtros.validated_data


@extend_schema_view(
    list=extend_schema(tags=ETIQUETA, summary="Listar localidades"),
    retrieve=extend_schema(tags=ETIQUETA, summary="Ver una localidad"),
)
class LocalidadViewSet(_CatalogoViewSet):
    """Localidades para los filtros por zona y el perfil (sin paginar)."""

    queryset = Localidad.objects.all()
    serializer_class = LocalidadSerializer
    pagination_class = None


@extend_schema_view(
    list=extend_schema(tags=ETIQUETA, summary="Listar áreas de estudio"),
    retrieve=extend_schema(tags=ETIQUETA, summary="Ver un área de estudio"),
)
class AreaEstudioViewSet(_CatalogoViewSet):
    queryset = AreaEstudio.objects.all()
    serializer_class = AreaEstudioSerializer
    pagination_class = None


@extend_schema_view(
    list=extend_schema(
        tags=ETIQUETA,
        summary="Buscar y filtrar carreras",
        parameters=[CarreraFiltroSerializer],
    ),
    retrieve=extend_schema(tags=ETIQUETA, summary="Ficha de una carrera"),
)
class CarreraViewSet(_CatalogoViewSet):
    pagination_class = PaginacionCarreras

    def get_queryset(self):
        queryset = Carrera.objects.filter(estado=PUBLICADA).select_related(
            "instituto", "area"
        )
        if self.action in ("favorito", "solicitar_informacion"):
            return queryset
        if self.action == "list":
            queryset = filtrar_carreras(
                queryset, self._filtros(CarreraFiltroSerializer)
            )
            return queryset.prefetch_related(
                Prefetch(
                    "ofertas",
                    queryset=OfertaSede.objects.select_related(
                        "sede__localidad"
                    ),
                )
            )
        return interacciones_selectors.carreras_para_ficha(
            queryset, self.request.user
        ).select_related("fuente").prefetch_related(
            Prefetch(
                "ofertas",
                queryset=OfertaSede.objects.select_related(
                    "sede__localidad"
                ).order_by("sede__localidad__nombre", "sede__direccion"),
            ),
            Prefetch(
                "periodos_inscripcion",
                queryset=PeriodoInscripcion.objects.select_related("fuente"),
            ),
        )

    def get_serializer_class(self):
        if self.action == "list":
            return CarreraListaSerializer
        return CarreraFichaSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        # CU03: cuenta la búsqueda como en la web. Las sugerencias del
        # buscador del inicio piden ``page_size`` y no cuentan.
        if "page_size" not in request.query_params:
            estadisticas_services.registrar_busqueda(request)
        pagina = self.paginate_queryset(queryset)
        zona = estadisticas_selectors.zona_para(
            request, request.query_params.getlist("provincia")
        )
        estadisticas_selectors.insignias(pagina, zona)
        serializer = self.get_serializer(pagina, many=True)
        return self.get_paginated_response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        carrera = self.get_object()
        usuario = request.user
        estadisticas_services.registrar_vista(request, carrera=carrera)
        estadisticas_selectors.insignias(
            [carrera], estadisticas_selectors.zona_para(request)
        )
        # ``acepta_leads`` y ``es_favorita`` ya vienen en la consulta.
        carrera.interesados = estadisticas_selectors.si_supera_umbral(
            carrera.personas_interesadas
        )
        carrera.umbral = estadisticas_selectors.umbral_minimo()
        carrera.lead_activo = (
            interacciones_services.lead_activo(usuario, carrera)
            if carrera.tiene_lead_activo else None
        )
        return Response(self.get_serializer(carrera).data)

    @extend_schema(
        tags=ETIQUETA,
        summary="Guardar (POST) o quitar (DELETE) de favoritos",
        description=(
            "RF09. Es idempotente: guardar una carrera ya guardada o quitar "
            "una que no estaba no cambia nada. Requiere sesión."
        ),
        request=None,
        responses={200: FavoritoEstadoSerializer},
    )
    @action(
        detail=True,
        methods=["post", "delete"],
        permission_classes=[IsAuthenticated],
    )
    def favorito(self, request, pk=None):
        carrera = self.get_object()
        guardada = interacciones_services.es_favorita(request.user, carrera)
        quiere_guardarla = request.method == "POST"
        if guardada != quiere_guardarla:
            guardada = interacciones_services.alternar_favorito(
                request.user, carrera
            )
        return Response({"es_favorita": guardada})

    @extend_schema(
        tags=ETIQUETA,
        summary="Pedir información al instituto (lead)",
        description=(
            "RF10 / CU08. Requiere sesión y consentimiento expreso. Solo "
            "para institutos con convenio vigente de captación o piloto "
            "(`acepta_leads` de la ficha). Responde 201 si creó la "
            "solicitud y 200 si ya había una vigente. Si no se puede, "
            "responde 400 con `code: solicitud_no_permitida`. En modo "
            "desarrollo (`envio_simulado: true`) no se manda el correo al "
            "instituto."
        ),
        request=SolicitudInformacionSerializer,
        responses={
            200: SolicitudCreadaSerializer,
            201: SolicitudCreadaSerializer,
            400: OpenApiResponse(description="Solicitud no permitida."),
        },
    )
    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsAuthenticated],
        url_path="solicitar-informacion",
    )
    def solicitar_informacion(self, request, pk=None):
        carrera = self.get_object()
        entrada = SolicitudInformacionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            lead, creado = interacciones_services.solicitar_informacion(
                request.user,
                carrera,
                consentimiento=entrada.validated_data["consentimiento"],
                consulta=entrada.validated_data.get("consulta", ""),
            )
        except interacciones_services.SolicitudNoPermitida as error:
            return Response(
                {"detail": str(error), "code": "solicitud_no_permitida"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "creado": creado,
                "envio_simulado": interacciones_services.envio_simulado(),
                "lead": LeadResumenSerializer(lead).data,
            },
            status=status.HTTP_201_CREATED if creado else status.HTTP_200_OK,
        )


@extend_schema_view(
    list=extend_schema(
        tags=ETIQUETA,
        summary="Buscar y filtrar institutos",
        parameters=[InstitutoFiltroSerializer],
    ),
    retrieve=extend_schema(tags=ETIQUETA, summary="Ficha de un instituto"),
)
class InstitutoViewSet(_CatalogoViewSet):
    def get_queryset(self):
        queryset = (
            Instituto.objects.annotate(
                cantidad_carreras=Count(
                    "carreras",
                    filter=Q(carreras__estado=PUBLICADA),
                    distinct=True,
                )
            )
            .filter(cantidad_carreras__gt=0)
            .prefetch_related(
                Prefetch(
                    "sedes",
                    queryset=Sede.objects.select_related("localidad"),
                )
            )
            .order_by("nombre", "id")
        )
        if self.action == "list":
            return filtrar_institutos(
                queryset, self._filtros(InstitutoFiltroSerializer)
            )
        return interacciones_selectors.institutos_para_ficha(
            queryset
        ).prefetch_related(
            Prefetch(
                "carreras",
                queryset=Carrera.objects.filter(estado=PUBLICADA)
                .select_related("area")
                .order_by("nombre"),
                to_attr="carreras_publicadas",
            )
        )

    def get_serializer_class(self):
        if self.action == "list":
            return InstitutoListaSerializer
        return InstitutoFichaSerializer

    def retrieve(self, request, *args, **kwargs):
        instituto = self.get_object()
        estadisticas_services.registrar_vista(request, instituto=instituto)
        # Total sin umbral, como la ficha del sitio (la de carrera sí lo
        # aplica).
        instituto.interesados = instituto.personas_interesadas
        instituto.umbral = estadisticas_selectors.umbral_minimo()
        return Response(self.get_serializer(instituto).data)


# ---------------------------------------------------------------------
# Portada, opciones del buscador y popularidad
# ---------------------------------------------------------------------
class _PublicaView(APIView):
    permission_classes = [AllowAny]


@extend_schema(
    tags=ETIQUETA,
    summary="Datos del inicio",
    description=(
        "Lo que muestra la portada web: total de carreras publicadas, "
        "búsquedas sugeridas, áreas con más carreras, últimas verificadas "
        "y popularidad (RF13, con umbral mínimo de personas)."
    ),
    responses={200: InicioSerializer},
)
class InicioView(_PublicaView):
    def get(self, request):
        zona = estadisticas_selectors.zona_para(request)
        areas = catalogo_selectors.areas_con_publicadas()[:AREAS_INICIO]
        return Response(
            {
                "total_publicadas": catalogo_selectors.total_publicadas(),
                "burbujas": catalogo_selectors.burbujas_inicio(),
                "areas": AreaConCantidadSerializer(areas, many=True).data,
                "destacadas": CarreraBreveSerializer(
                    catalogo_selectors.carreras_destacadas(), many=True
                ).data,
                "mas_guardadas": CarreraBreveSerializer(
                    estadisticas_selectors.mas_guardadas_semana(
                        POPULARES_INICIO
                    ),
                    many=True,
                ).data,
                "en_tendencia": CarreraBreveSerializer(
                    estadisticas_selectors.en_tendencia(
                        zona, POPULARES_INICIO
                    ),
                    many=True,
                ).data,
                "zona_tendencia": {"nombre": zona.nombre},
                "contacto_email": settings.CONTACTO_EMAIL or "",
            }
        )


@extend_schema(
    tags=ETIQUETA,
    summary="Opciones del buscador",
    description=(
        "Grupos de casillas (zona, modalidad, duración, turno y gestión), "
        "áreas con carreras publicadas y su cantidad, y los órdenes, "
        "iguales a los del buscador web."
    ),
    responses={200: FiltrosSerializer},
)
class FiltrosView(_PublicaView):
    def get(self, request):
        return Response(
            {
                "grupos": [
                    {
                        "nombre": nombre,
                        "titulo": titulo,
                        "opciones": _opciones(opciones),
                    }
                    for nombre, titulo, opciones in grupos_de_filtros()
                ],
                "areas": AreaConCantidadSerializer(
                    catalogo_selectors.areas_con_publicadas(), many=True
                ).data,
                "ordenes": _opciones(OPCIONES_ORDEN),
            }
        )


@extend_schema(
    tags=ETIQUETA,
    summary="Carreras en tendencia en la zona",
    description=(
        "RF13. La zona es la localidad del perfil; sin perfil, la "
        "provincia filtrada (si hay una sola) o todo CABA y GBA."
    ),
    parameters=[
        OpenApiParameter(
            "provincia", str, many=True,
            description="Zonas filtradas en el buscador.",
        ),
    ],
    responses={200: TendenciasSerializer},
)
class TendenciasView(_PublicaView):
    def get(self, request):
        zona = estadisticas_selectors.zona_para(
            request, request.query_params.getlist("provincia")
        )
        carreras = estadisticas_selectors.en_tendencia(
            zona, TENDENCIA_BUSCADOR
        )
        return Response(
            {
                "zona": {"nombre": zona.nombre},
                "carreras": CarreraBreveSerializer(carreras, many=True).data,
            }
        )
