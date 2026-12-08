"""Serializers de autenticación: validan la entrada y arman la salida.

La lógica de negocio vive en ``apps.cuentas.servicios``.
"""
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.cuentas import servicios
from apps.cuentas.correo import validar_correo_real
from apps.cuentas.models import Usuario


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

    class Meta:
        model = Usuario
        fields = [
            "id",
            "email",
            "nombre",
            "rol",
            "declara_mayor_18",
            "acepta_terminos_en",
            "fecha_alta",
        ]
        read_only_fields = fields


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
        if Usuario.objects.filter(email__iexact=valor).exists():
            raise serializers.ValidationError(
                "Ya existe una cuenta con este correo."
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
        return servicios.registrar_usuario(
            email=validated_data["email"],
            nombre=validated_data["nombre"],
            password=validated_data["password"],
        )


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
