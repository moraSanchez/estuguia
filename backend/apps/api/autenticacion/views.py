"""Vistas de autenticación de la API v1.

Todas devuelven JSON. Registro, login y Google entregan el par de tokens
JWT (``access`` de 30 minutos y ``refresh`` de 7 días) que la app Android
manda en ``Authorization: Bearer <access>``.
"""
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.cuentas import google, servicios

from .serializers import (
    GoogleSerializer,
    LoginSerializer,
    LogoutSerializer,
    RecuperarContrasenaSerializer,
    RegistroSerializer,
    RestablecerContrasenaSerializer,
    TokensSerializer,
    tokens_para,
)

ETIQUETA = ["Autenticación"]


class _AutenticacionView(APIView):
    """Base: endpoints públicos con límite de intentos (RNF03)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "autenticacion"


def _error(error, codigo_http=status.HTTP_400_BAD_REQUEST):
    return Response(
        {"detail": error.mensaje, "code": error.codigo}, status=codigo_http
    )


@extend_schema(
    tags=ETIQUETA,
    summary="Registrarse con correo y contraseña",
    request=RegistroSerializer,
    responses={201: TokensSerializer},
)
class RegistroView(_AutenticacionView):
    def post(self, request):
        serializer = RegistroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario = serializer.save()
        return Response(tokens_para(usuario), status=status.HTTP_201_CREATED)


@extend_schema(
    tags=ETIQUETA,
    summary="Iniciar sesión con correo y contraseña",
    responses={200: TokensSerializer},
)
class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "autenticacion"


@extend_schema(
    tags=ETIQUETA,
    summary="Iniciar sesión o registrarse con Google",
    description=(
        "Recibe el ID token de Google Sign-In. Si la cuenta no existe, se "
        "crea solo si `declara_mayor_18` y `acepta_terminos` son `true`; "
        "si faltan, responde 400 con `code: faltan_declaraciones` para "
        "que el cliente las pida y reintente."
    ),
    request=GoogleSerializer,
    responses={
        200: TokensSerializer,
        201: TokensSerializer,
        400: OpenApiResponse(description="Token inválido o faltan datos."),
        403: OpenApiResponse(description="Cuenta desactivada."),
        409: OpenApiResponse(description="Correo vinculado a otro Google."),
    },
)
class GoogleView(_AutenticacionView):
    def post(self, request):
        serializer = GoogleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data
        try:
            identidad = google.verificar_id_token(datos["id_token"])
        except google.TokenGoogleInvalido as error:
            return Response(
                {"detail": str(error), "code": "token_google_invalido"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            usuario, creado = servicios.ingresar_con_google(
                identidad,
                declara_mayor_18=datos["declara_mayor_18"],
                acepta_terminos=datos["acepta_terminos"],
            )
        except servicios.CuentaInactiva as error:
            return _error(error, status.HTTP_403_FORBIDDEN)
        except servicios.CuentaGoogleEnConflicto as error:
            return _error(error, status.HTTP_409_CONFLICT)
        except servicios.FaltanDeclaraciones as error:
            return _error(error)
        return Response(
            tokens_para(usuario),
            status=status.HTTP_201_CREATED if creado else status.HTTP_200_OK,
        )


@extend_schema(
    tags=ETIQUETA,
    summary="Cerrar sesión",
    description="Invalida el refresh token (queda en la lista negra).",
    request=LogoutSerializer,
    responses={205: None, 400: OpenApiResponse(description="Token inválido")},
)
class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            RefreshToken(serializer.validated_data["refresh"]).blacklist()
        except TokenError:
            return Response(
                {
                    "detail": "El token no es válido o ya venció.",
                    "code": "token_invalido",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_205_RESET_CONTENT)


@extend_schema(
    tags=ETIQUETA,
    summary="Pedir el correo de recuperación de contraseña",
    description=(
        "Siempre responde 200, exista o no la cuenta, para no revelar qué "
        "correos están registrados."
    ),
    request=RecuperarContrasenaSerializer,
    responses={200: OpenApiResponse(description="Pedido recibido.")},
)
class RecuperarContrasenaView(_AutenticacionView):
    def post(self, request):
        serializer = RecuperarContrasenaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        servicios.enviar_recuperacion_contrasena(
            serializer.validated_data["email"]
        )
        return Response(
            {
                "detail": "Si el correo está registrado, te enviamos un "
                "enlace para restablecer la contraseña."
            }
        )


@extend_schema(
    tags=ETIQUETA,
    summary="Restablecer la contraseña con el enlace del correo",
    request=RestablecerContrasenaSerializer,
    responses={200: OpenApiResponse(description="Contraseña actualizada.")},
)
class RestablecerContrasenaView(_AutenticacionView):
    def post(self, request):
        serializer = RestablecerContrasenaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        servicios.restablecer_contrasena(
            serializer.validated_data["usuario"],
            serializer.validated_data["password"],
        )
        return Response({"detail": "Tu contraseña se actualizó."})
