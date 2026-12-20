"""Vistas de autenticación de la API v1.

Todas devuelven JSON. Registro, login y Google entregan el par de tokens
JWT (``access`` de 30 minutos y ``refresh`` de 7 días) que la app Android
manda en ``Authorization: Bearer <access>``.
"""
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from django.conf import settings

from apps.cuentas import google, servicios

from .serializers import (
    CODIGO_PENDIENTE,
    LOGIN_INVALIDO,
    LOGIN_PENDIENTE,
    GoogleSerializer,
    LoginSerializer,
    LogoutSerializer,
    RecuperarContrasenaSerializer,
    ReenviarActivacionSerializer,
    ReenvioSerializer,
    RegistroPendienteSerializer,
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
    description=(
        "Como la web, la cuenta queda pendiente: se manda un enlace de "
        "activación por correo (se abre en el navegador) y después se "
        "inicia sesión. Si el correo ya tiene un registro pendiente, 400 "
        "con `code: cuenta_pendiente`. Si el correo no pudo salir, la "
        "cuenta se crea igual con `correo_enviado: false` y se puede "
        "pedir el reenvío."
    ),
    request=RegistroSerializer,
    responses={201: RegistroPendienteSerializer},
)
class RegistroView(_AutenticacionView):
    def post(self, request):
        serializer = RegistroSerializer(data=request.data)
        if not serializer.is_valid():
            errores = dict(serializer.errors)
            codigos = [e.code for e in serializer.errors.get("email", [])]
            if CODIGO_PENDIENTE in codigos:
                errores["code"] = CODIGO_PENDIENTE
            return Response(errores, status=status.HTTP_400_BAD_REQUEST)
        usuario = serializer.save()
        return Response(
            RegistroPendienteSerializer({
                "pendiente": True,
                "email": usuario.email,
                "correo_enviado": usuario.activacion_enviada,
                "espera_segundos": settings.ACTIVACION_REENVIO_SEGUNDOS,
                "validez_horas": settings.ACTIVACION_VALIDEZ_HORAS,
            }).data,
            status=status.HTTP_201_CREATED,
        )


@extend_schema(
    tags=ETIQUETA,
    summary="Reenviar el correo de activación",
    description=(
        "Mismo mensaje exista o no la cuenta (no revela correos). Con "
        "espera mínima entre pedidos y tope por hora."
    ),
    request=ReenviarActivacionSerializer,
    responses={200: ReenvioSerializer},
)
class ReenviarActivacionView(_AutenticacionView):
    def post(self, request):
        serializer = ReenviarActivacionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        _, limitado = servicios.reenviar_activacion(
            serializer.validated_data["email"]
        )
        detalle = (
            "Ya te mandamos un enlace hace muy poco. Esperá un minuto y "
            "revisá también la carpeta de spam."
            if limitado else
            "Si hay una cuenta pendiente con ese correo, te mandamos un "
            "enlace nuevo."
        )
        return Response(ReenvioSerializer({
            "limitado": limitado,
            "detail": detalle,
            "espera_segundos": settings.ACTIVACION_REENVIO_SEGUNDOS,
        }).data)


@extend_schema(
    tags=ETIQUETA,
    summary="Iniciar sesión con correo y contraseña",
    description=(
        "401 `{detail, code: \"credenciales_invalidas\"}` con el mensaje "
        "de la web. Si la cuenta espera la activación por correo (y la "
        "contraseña es correcta), 403 `{detail, code: "
        "\"cuenta_pendiente\", email}`."
    ),
    responses={
        200: TokensSerializer,
        401: OpenApiResponse(description="Correo o contraseña inválidos."),
        403: OpenApiResponse(description="Cuenta sin activar."),
    },
)
class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "autenticacion"

    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except AuthenticationFailed:
            email = str(request.data.get("email", "")).strip()
            password = str(request.data.get("password", ""))
            if servicios.cuenta_pendiente(email, password):
                return Response(
                    {
                        "detail": LOGIN_PENDIENTE,
                        "code": CODIGO_PENDIENTE,
                        "email": email.lower(),
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            return Response(
                {"detail": LOGIN_INVALIDO, "code": "credenciales_invalidas"},
                status=status.HTTP_401_UNAUTHORIZED,
            )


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
                "detail": "Si el email está registrado, te enviamos un "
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
