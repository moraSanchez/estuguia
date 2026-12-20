"""Serializers de autenticación: validan la entrada y arman la salida.

La lógica de negocio vive en ``apps.cuentas.servicios``.
"""
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.api.permisos import es_equipo
from apps.cuentas import servicios
from apps.cuentas.correo import validar_correo_real
from apps.cuentas.models import Usuario

CODIGO_PENDIENTE = "cuenta_pendiente"
REGISTRO_PENDIENTE = (
    "Ya empezaste el registro con este correo. Revisá tu bandeja de "
    "entrada o pedí un nuevo enlace de activación."
)
LOGIN_PENDIENTE = (
    "Todavía no activaste tu cuenta. Abrí el enlace que te mandamos por "
    "correo o pedí uno nuevo."
)
LOGIN_INVALIDO = (
    "El email o la contraseña no son válidos. Por favor, revisá los datos."
)


def tokens_para(usuario):
    """Par de tokens JWT + datos básicos del usuario."""
    refresh = RefreshToken.for_user(usuario)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "usuario": UsuarioResumenSerializer(usuario).data,
    }


class UsuarioResumenSerializer(serializers.ModelSerializer):
    """Datos del usuario que se devuelven al iniciar sesión."""

    es_equipo = serializers.SerializerMethodField(
        help_text="Equipo de EstuGuía: la app muestra la pestaña Admin."
    )

    class Meta:
        model = Usuario
        fields = [
            "id",
            "email",
            "nombre",
            "rol",
            "es_equipo",
            "declara_mayor_18",
            "acepta_terminos_en",
            "fecha_alta",
        ]
        read_only_fields = fields

    def get_es_equipo(self, usuario) -> bool:
        return es_equipo(usuario)


class TokensSerializer(serializers.Serializer):
    """Respuesta de registro, login y Google (solo para la documentación)."""

    access = serializers.CharField()
    refresh = serializers.CharField()
    usuario = UsuarioResumenSerializer()


class _DeclaracionesMixin(serializers.Serializer):
    declara_mayor_18 = serializers.BooleanField(
        help_text="Declaración de tener 18 años cumplidos."
    )
    acepta_terminos = serializers.BooleanField(
        help_text="Aceptación de los Términos y Condiciones."
    )


class RegistroSerializer(_DeclaracionesMixin):
    email = serializers.EmailField()
    nombre = serializers.CharField(max_length=150)
    password = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )

    def validate_email(self, valor):
        valor = valor.lower()
        existente = Usuario.objects.filter(email__iexact=valor).first()
        if existente is not None and existente.verificacion_pendiente:
            # Mismo texto que `RegistroForm`; la vista agrega el código.
            raise serializers.ValidationError(
                REGISTRO_PENDIENTE, code=CODIGO_PENDIENTE
            )
        if existente is not None:
            raise serializers.ValidationError(
                "Este email ya está registrado. Iniciá sesión."
            )
        # Correo real: sintaxis, no descartable y dominio con MX.
        try:
            validar_correo_real(valor)
        except DjangoValidationError as error:
            raise serializers.ValidationError(list(error.messages))
        return valor

    def validate_declara_mayor_18(self, valor):
        if not valor:
            raise serializers.ValidationError(
                "ESTUGUIA es solo para personas mayores de 18 años."
            )
        return valor

    def validate_acepta_terminos(self, valor):
        if not valor:
            raise serializers.ValidationError(
                "Tenés que aceptar los Términos y Condiciones."
            )
        return valor

    def validate(self, attrs):
        # Valida la contraseña contra AUTH_PASSWORD_VALIDATORS, incluida
        # la similitud con el correo y el nombre.
        candidato = Usuario(email=attrs["email"], nombre=attrs["nombre"])
        try:
            password_validation.validate_password(
                attrs["password"], user=candidato
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {"password": list(error.messages)}
            )
        return attrs

    def create(self, validated_data):
        # Como la web: la cuenta queda pendiente hasta abrir el enlace
        # que se manda por correo.
        return servicios.registrar_usuario(
            email=validated_data["email"],
            nombre=validated_data["nombre"],
            password=validated_data["password"],
            verificar_correo=True,
        )


class RegistroPendienteSerializer(serializers.Serializer):
    """Respuesta del registro: la cuenta espera la activación por correo."""

    pendiente = serializers.BooleanField()
    email = serializers.EmailField()
    correo_enviado = serializers.BooleanField(
        help_text="False si el correo de activación no pudo salir."
    )
    espera_segundos = serializers.IntegerField(
        help_text="Espera mínima antes de pedir otro correo."
    )
    validez_horas = serializers.IntegerField(
        help_text="Horas que vale el enlace de activación."
    )


class ReenviarActivacionSerializer(serializers.Serializer):
    email = serializers.EmailField(
        error_messages={
            "invalid": "Ingresá un correo electrónico válido.",
            "required": "Ingresá un correo electrónico válido.",
            "blank": "Ingresá un correo electrónico válido.",
        }
    )


class ReenvioSerializer(serializers.Serializer):
    """Respuesta del reenvío (mismos textos que la web)."""

    limitado = serializers.BooleanField(
        help_text="`true` si se pidió hace muy poco (no se mandó)."
    )
    detail = serializers.CharField()
    espera_segundos = serializers.IntegerField()


class LoginSerializer(TokenObtainPairSerializer):
    """Login con correo y contraseña; agrega el usuario a la respuesta."""

    def validate(self, attrs):
        datos = super().validate(attrs)
        datos["usuario"] = UsuarioResumenSerializer(self.user).data
        return datos


class GoogleSerializer(serializers.Serializer):
    id_token = serializers.CharField(
        help_text="ID token que devuelve Google Sign-In en la app o la web."
    )
    declara_mayor_18 = serializers.BooleanField(
        default=False,
        help_text="Obligatorio (true) solo si la cuenta todavía no existe.",
    )
    acepta_terminos = serializers.BooleanField(
        default=False,
        help_text="Obligatorio (true) solo si la cuenta todavía no existe.",
    )


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(help_text="Refresh token a invalidar.")


class RecuperarContrasenaSerializer(serializers.Serializer):
    email = serializers.EmailField()


class RestablecerContrasenaSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    password = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )

    def validate(self, attrs):
        try:
            usuario = servicios.usuario_desde_enlace(
                attrs["uid"], attrs["token"]
            )
        except servicios.EnlaceRecuperacionInvalido as error:
            raise serializers.ValidationError(
                {"token": [error.mensaje]}, code=error.codigo
            )
        try:
            password_validation.validate_password(
                attrs["password"], user=usuario
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {"password": list(error.messages)}
            )
        attrs["usuario"] = usuario
        return attrs
