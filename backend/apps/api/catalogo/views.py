"""Vistas públicas del catálogo (RF04, RF05, CU03, CU04).

No requieren sesión: la búsqueda y las fichas se pueden usar sin
registrarse. Solo se muestran carreras en estado ``publicada``; los
institutos aparecen si tienen al menos una carrera publicada.
"""
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from django.db.models import Count, Prefetch, Q

from apps.catalogo.models import (
    AreaEstudio,
    Carrera,
    Instituto,
    Localidad,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)

from .filtros import (
    CarreraFiltroSerializer,
    InstitutoFiltroSerializer,
    filtrar_carreras,
    filtrar_institutos,
)
from .serializers import (
    AreaEstudioSerializer,
    CarreraFichaSerializer,
    CarreraListaSerializer,
    InstitutoFichaSerializer,
    InstitutoListaSerializer,
    LocalidadSerializer,
)

ETIQUETA = ["Catálogo"]
PUBLICADA = Carrera.Estado.PUBLICADA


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
    def get_queryset(self):
        queryset = Carrera.objects.filter(estado=PUBLICADA).select_related(
            "instituto", "area"
        )
        if self.action == "list":
            queryset = filtrar_carreras(
                queryset, self._filtros(CarreraFiltroSerializer)
            )
            return queryset.prefetch_related("ofertas__sede__localidad")
        return queryset.select_related("fuente").prefetch_related(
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
        return queryset.prefetch_related(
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
