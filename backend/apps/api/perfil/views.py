"""«Mi perfil» (RF03) y los derechos de la Ley 25.326 (RF12, CU10).

Igual que ``web/views.py`` (perfil) y ``web/views_derechos.py``: la foto se
procesa con ``apps.cuentas.avatar`` y la descarga y la baja de la cuenta
con ``apps.cuentas.derechos``.
"""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.http import Http404, HttpResponse
from django.utils import timezone

from apps.catalogo import selectors as catalogo_selectors
from apps.cuentas import avatar, derechos
from apps.cuentas.models import RangoEtario
from apps.web.forms import ContrasenaForm

from .serializers import (
    MAX_AREAS_INTERES,
    CambioContrasenaSerializer,
    ContrasenaSerializer,
    EliminarCuentaSerializer,
    FotoSerializer,
    OpcionesPerfilSerializer,
    PerfilSerializer,
)

ETIQUETA = ["Perfil"]

FORMATOS = {
    "json": (derechos.exportar_json, "application/json", "json"),
    "csv": (derechos.exportar_csv, "application/zip", "zip"),
}


def _error(mensaje, codigo):
    return Response({"detail": mensaje, "code": codigo},
                    status=status.HTTP_400_BAD_REQUEST)


@extend_schema_view(
    get=extend_schema(tags=ETIQUETA, summary="Ver mi perfil"),
    patch=extend_schema(
        tags=ETIQUETA,
        summary="Editar mi perfil",
        description="Nombre, nombre visible, zona (localidad), rango de "
                    "edad y áreas de interés (RF03).",
    ),
)
class PerfilView(generics.RetrieveUpdateAPIView):
    serializer_class = PerfilSerializer
    permission_classes = [IsAuthenticated]
    # Solo PATCH: los cambios son parciales (no hace falta mandar todo).
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class OpcionesPerfilView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Opciones del formulario del perfil",
        description="Zonas, áreas, rangos de edad, el tope de áreas y la "
                    "frase para eliminar la cuenta.",
        responses=OpcionesPerfilSerializer,
    )
    def get(self, request):
        datos = {
            "localidades": catalogo_selectors.localidades(),
            "areas": catalogo_selectors.areas(),
            "rangos_etarios": [{"valor": v, "etiqueta": e}
                               for v, e in RangoEtario.choices],
            "max_areas_interes": MAX_AREAS_INTERES,
            "frase_confirmacion": derechos.FRASE_CONFIRMACION,
        }
        return Response(OpcionesPerfilSerializer(datos).data)


CONTRASENA_CAMBIADA = "Tu contraseña se actualizó."
CONTRASENA_CREADA = (
    "¡Listo! Ya podés ingresar también con tu email y contraseña."
)


class ContrasenaView(APIView):
    """Tarjeta «Seguridad»: cambiar la contraseña o crear la primera.

    Usa el mismo formulario que ``web:perfil_contrasena``. Los tokens de
    la app siguen vigentes.
    """

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "autenticacion"

    @extend_schema(
        tags=ETIQUETA,
        summary="Cambiar o crear mi contraseña",
        description="Con contraseña (`tiene_contrasena: true`) pide "
                    "`actual`, `nueva` y `repetida`; con una cuenta solo de "
                    "Google, `nueva` y `repetida` (`actual` se ignora). "
                    "400 con una lista de mensajes por campo, los mismos "
                    "de la web. 10 intentos por minuto.",
        request=ContrasenaSerializer,
        responses={200: CambioContrasenaSerializer, 400: OpenApiResponse(
            description="`{actual|nueva|repetida: [mensajes]}`")},
    )
    def post(self, request):
        datos = request.data if hasattr(request.data, "get") else {}
        tenia = request.user.has_usable_password()
        form = ContrasenaForm(request.user, {
            campo: str(datos.get(campo, ""))
            for campo in ("actual", "nueva", "repetida")
        })
        if not form.is_valid():
            return Response(
                {campo: list(mensajes)
                 for campo, mensajes in form.errors.items()},
                status=status.HTTP_400_BAD_REQUEST,
            )
        form.save()
        return Response(CambioContrasenaSerializer({
            "mensaje": CONTRASENA_CAMBIADA if tenia else CONTRASENA_CREADA,
            "perfil": request.user,
        }).data)


class FotoView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        tags=ETIQUETA,
        summary="Mi foto de perfil",
        description="WebP de 256 × 256. Solo la propia; 404 sin foto.",
        responses={(200, "image/webp"): OpenApiTypes.BINARY, 404: None},
    )
    def get(self, request):
        try:
            foto = request.user.avatar
        except ObjectDoesNotExist:
            raise Http404("Sin foto de perfil.")
        respuesta = HttpResponse(bytes(foto.imagen),
                                 content_type=foto.tipo_contenido)
        respuesta["Cache-Control"] = "private, max-age=31536000, immutable"
        respuesta["X-Content-Type-Options"] = "nosniff"
        return respuesta

    @extend_schema(
        tags=ETIQUETA,
        summary="Subir o cambiar mi foto",
        description="Multipart con `foto`. 400 `{detail, code: "
                    "\"foto_invalida\"}` con el mensaje de la web.",
        request={"multipart/form-data": FotoSerializer},
        responses={200: PerfilSerializer, 400: OpenApiResponse(
            description="Foto no válida.")},
    )
    def put(self, request):
        entrada = FotoSerializer(data=request.data)
        if not entrada.is_valid():
            return _error("Elegí una foto.", "foto_invalida")
        try:
            avatar.guardar_avatar(request.user,
                                  entrada.validated_data["foto"])
        except ValidationError as error:
            return _error(" ".join(error.messages), "foto_invalida")
        return Response(PerfilSerializer(request.user).data)

    @extend_schema(
        tags=ETIQUETA,
        summary="Quitar mi foto",
        responses={200: PerfilSerializer},
    )
    def delete(self, request):
        avatar.quitar_avatar(request.user)
        return Response(PerfilSerializer(request.user).data)


class MisDatosView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Descargar mis datos (Ley 25.326)",
        description="Perfil, resultados del test, favoritos, solicitudes, "
                    "mensajes, actividad y comunidad. `json` o `csv` (ZIP "
                    "con un CSV por sección).",
        parameters=[OpenApiParameter(
            "formato", str, enum=list(FORMATOS), required=False,
        )],
        responses={(200, "application/octet-stream"): OpenApiTypes.BINARY},
    )
    def get(self, request):
        formato = request.query_params.get("formato", "json")
        if formato not in FORMATOS:
            formato = "json"
        exportar, tipo, extension = FORMATOS[formato]
        respuesta = HttpResponse(exportar(request.user), content_type=tipo)
        nombre = (
            f"estuguia-mis-datos-{timezone.localdate():%Y%m%d}.{extension}"
        )
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        respuesta["Cache-Control"] = "no-store"
        return respuesta


class EliminarCuentaView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=ETIQUETA,
        summary="Eliminar mi cuenta (Ley 25.326)",
        description="Hay que escribir la frase de confirmación y, si la "
                    "cuenta tiene contraseña, la contraseña. 204; 400 "
                    "`{detail, code: \"cuenta_no_eliminable\"}`.",
        request=EliminarCuentaSerializer,
        responses={204: None, 400: OpenApiResponse(
            description="No se pudo eliminar.")},
    )
    def post(self, request):
        entrada = EliminarCuentaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            derechos.eliminar_cuenta(
                request.user,
                confirmacion=entrada.validated_data["confirmacion"],
                contrasena=entrada.validated_data["contrasena"],
            )
        except derechos.CuentaNoEliminable as error:
            return _error(str(error), "cuenta_no_eliminable")
        return Response(status=status.HTTP_204_NO_CONTENT)
