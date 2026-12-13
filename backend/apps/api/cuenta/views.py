"""«Mis favoritos» y «Mis consultas» de la persona logueada (RF09, RF10).

Igual que ``web/views_favoritos.py`` y ``web/views_consultas.py``: solo
se ven los datos propios (lo de otra persona da 404), abrir un hilo marca
como leídas las respuestas del instituto y las reglas de los mensajes
viven en ``apps.interacciones.services``.
"""
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cuentas.models import Usuario
from apps.interacciones import selectors
from apps.interacciones import services as interacciones_services

from .serializers import (
    ConsultaCerradaSerializer,
    ConsultaDetalleSerializer,
    ConsultaListaSerializer,
    FavoritoSerializer,
    MensajeNuevoSerializer,
    SolicitudRevocadaSerializer,
    SolicitudSerializer,
)

ETIQUETA = ["Mi cuenta"]


class SinLectorInstitucional(BasePermission):
    """Los institutos responden desde el panel de la web."""

    message = (
        "Las consultas de tu instituto se responden desde el panel "
        "institucional de la web."
    )

    def has_permission(self, request, view):
        return (
            getattr(request.user, "rol", "")
            != Usuario.Rol.LECTOR_INSTITUCIONAL
        )


class _CuentaView(APIView):
    permission_classes = [IsAuthenticated]


class _ConsultasView(_CuentaView):
    permission_classes = [IsAuthenticated, SinLectorInstitucional]

    def detalle(self, lead):
        lead.refresh_from_db()
        contexto = {"mensajes": selectors.mensajes_de(lead)}
        return ConsultaDetalleSerializer(lead, context=contexto).data


# ---------------------------------------------------------------------
# Mis favoritos
# ---------------------------------------------------------------------
class FavoritosView(_CuentaView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Mis carreras guardadas",
        description="La más reciente primero.",
        responses=FavoritoSerializer(many=True),
    )
    def get(self, request):
        favoritos = selectors.favoritos_de(request.user)
        return Response(FavoritoSerializer(favoritos, many=True).data)


class FavoritoView(_CuentaView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Quitar una carrera de mis favoritos",
        description="404 si la carrera no estaba guardada.",
        responses={204: None},
    )
    def delete(self, request, carrera_id):
        favorito = selectors.favorito_de(request.user, carrera_id)
        interacciones_services.alternar_favorito(
            request.user, favorito.carrera
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class SolicitudesView(_CuentaView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Mis solicitudes de información",
        description="La más reciente primero.",
        responses=SolicitudSerializer(many=True),
    )
    def get(self, request):
        solicitudes = selectors.solicitudes_de(request.user)
        return Response(SolicitudSerializer(solicitudes, many=True).data)


class RevocarSolicitudView(_CuentaView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Revocar el permiso de una solicitud",
        description=(
            "Deja de compartir los datos con el instituto y, si ya se los "
            "habíamos enviado, le avisa. `revocado` es false si ya estaba "
            "revocado."
        ),
        request=None,
        responses=SolicitudRevocadaSerializer,
    )
    def post(self, request, pk):
        lead = selectors.consulta_de(request.user, pk)
        revocado = interacciones_services.revocar_consentimiento(lead)
        lead.refresh_from_db()
        return Response(
            {"revocado": revocado, "solicitud": SolicitudSerializer(lead).data}
        )


# ---------------------------------------------------------------------
# Mis consultas
# ---------------------------------------------------------------------
class ConsultasView(_ConsultasView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Mis consultas (conversaciones con institutos)",
        description="La de actividad más reciente primero.",
        responses=ConsultaListaSerializer(many=True),
    )
    def get(self, request):
        consultas = selectors.consultas_de(request.user)
        return Response(ConsultaListaSerializer(consultas, many=True).data)


class ConsultaView(_ConsultasView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Ver una conversación",
        description=(
            "Marca como leídas las respuestas del instituto, igual que al "
            "abrirla en la web."
        ),
        responses=ConsultaDetalleSerializer,
    )
    def get(self, request, pk):
        lead = selectors.consulta_de(request.user, pk)
        interacciones_services.marcar_leidos_por_estudiante(lead)
        return Response(self.detalle(lead))


class MensajesView(_ConsultasView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Escribirle al instituto",
        description=(
            "Responde la conversación actualizada. Si no se puede (vacío, "
            "muy largo, consulta cerrada o revocada), responde 400 con "
            "`code: mensaje_no_permitido`."
        ),
        request=MensajeNuevoSerializer,
        responses={
            201: ConsultaDetalleSerializer,
            400: OpenApiResponse(description="Mensaje no permitido."),
        },
    )
    def post(self, request, pk):
        lead = selectors.consulta_de(request.user, pk)
        entrada = MensajeNuevoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            interacciones_services.enviar_mensaje_estudiante(
                lead, request.user, entrada.validated_data["cuerpo"]
            )
        except interacciones_services.MensajeNoPermitido as error:
            return Response(
                {"detail": str(error), "code": "mensaje_no_permitido"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(self.detalle(lead), status=status.HTTP_201_CREATED)


class CerrarConsultaView(_ConsultasView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Cerrar una conversación",
        description=(
            "Ni la persona ni el instituto pueden escribir más. `cerrada` "
            "es false si ya no estaba abierta."
        ),
        request=None,
        responses=ConsultaCerradaSerializer,
    )
    def post(self, request, pk):
        lead = selectors.consulta_de(request.user, pk)
        cerrada = interacciones_services.cerrar_consulta(lead, request.user)
        return Response({"cerrada": cerrada, "consulta": self.detalle(lead)})
