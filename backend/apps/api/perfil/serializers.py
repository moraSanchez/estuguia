"""Serializer del perfil: se leen objetos completos y se escriben IDs.

- Lectura: ``localidad`` y ``areas_interes`` vienen con nombre y datos.
- Escritura: se mandan ``localidad_id`` y ``areas_interes_ids``.
"""
from rest_framework import serializers

from apps.api.catalogo.serializers import (
    AreaEstudioSerializer,
    LocalidadSerializer,
    OpcionSerializer,
)
from apps.api.permisos import es_equipo
from apps.catalogo.models import AreaEstudio, Localidad
from apps.comunidad import selectors as comunidad_selectors
from apps.cuentas import derechos
from apps.cuentas.models import RangoEtario, Usuario
from apps.interacciones import services as interacciones_services

MAX_AREAS_INTERES = 10


class PerfilSerializer(serializers.ModelSerializer):
    localidad = LocalidadSerializer(read_only=True)
    areas_interes = AreaEstudioSerializer(many=True, read_only=True)

    localidad_id = serializers.PrimaryKeyRelatedField(
        source="localidad",
        queryset=Localidad.objects.all(),
        allow_null=True,
        required=False,
        write_only=True,
        help_text="ID de la localidad (zona). null para borrarla.",
    )
    areas_interes_ids = serializers.PrimaryKeyRelatedField(
        source="areas_interes",
        queryset=AreaEstudio.objects.all(),
        many=True,
        required=False,
        write_only=True,
        help_text="IDs de las áreas de interés. Reemplaza la lista entera.",
    )

    tiene_google = serializers.SerializerMethodField()
    tiene_contrasena = serializers.SerializerMethodField()
    # Barra superior de la app, igual que ``parciales/nav.html``.
    nombre_para_mostrar = serializers.CharField(read_only=True)
    iniciales = serializers.CharField(read_only=True)
    tiene_avatar = serializers.BooleanField(read_only=True)
    avatar_version = serializers.IntegerField(
        read_only=True,
        help_text="Cambia con cada foto (0 = sin foto): sirve de caché.",
    )
    rango_etario = serializers.ChoiceField(
        choices=RangoEtario.choices, allow_blank=True, required=False,
        help_text="Vacío: «Prefiero no decirlo».",
    )
    es_equipo = serializers.SerializerMethodField(
        help_text="Staff de EstuGuía («· Equipo EstuGuía»)."
    )
    puede_eliminarse = serializers.SerializerMethodField(
        help_text="Puede darse de baja desde el perfil (solo estudiantes)."
    )
    consultas_sin_leer = serializers.SerializerMethodField(
        help_text="Respuestas de institutos sin leer («Mis consultas»)."
    )
    comunidad_sin_leer = serializers.SerializerMethodField(
        help_text="Respuestas sin leer en publicaciones propias de la "
                  "comunidad (punto rojo de «Comunidad»)."
    )

    class Meta:
        model = Usuario
        fields = [
            "id",
            "email",
            "nombre",
            "nombre_visible",
            "rol",
            "localidad",
            "localidad_id",
            "rango_etario",
            "areas_interes",
            "areas_interes_ids",
            "declara_mayor_18",
            "acepta_terminos_en",
            "fecha_alta",
            "tiene_google",
            "tiene_contrasena",
            "nombre_para_mostrar",
            "iniciales",
            "tiene_avatar",
            "avatar_version",
            "consultas_sin_leer",
            "comunidad_sin_leer",
            "es_equipo",
            "puede_eliminarse",
        ]
        read_only_fields = [
            "id",
            "email",
            "rol",
            "declara_mayor_18",
            "acepta_terminos_en",
            "fecha_alta",
        ]

    def get_tiene_google(self, usuario) -> bool:
        return bool(usuario.google_sub)

    def get_tiene_contrasena(self, usuario) -> bool:
        return usuario.has_usable_password()

    def get_consultas_sin_leer(self, usuario) -> int:
        return interacciones_services.consultas_sin_leer(usuario)

    def get_comunidad_sin_leer(self, usuario) -> int:
        return comunidad_selectors.notificaciones_sin_leer(usuario)

    def get_es_equipo(self, usuario) -> bool:
        return es_equipo(usuario)

    def get_puede_eliminarse(self, usuario) -> bool:
        return derechos.puede_eliminarse(usuario)

    def validate_nombre_visible(self, valor):
        """Igual que ``PerfilForm``: sin espacios de más."""
        return " ".join((valor or "").split())

    def validate_nombre(self, valor):
        valor = valor.strip()
        if not valor:
            raise serializers.ValidationError(
                "El nombre no puede quedar vacío."
            )
        return valor

    def validate_areas_interes_ids(self, areas):
        areas = list(dict.fromkeys(areas))  # sin repetidas, mismo orden
        if len(areas) > MAX_AREAS_INTERES:
            raise serializers.ValidationError(
                f"Podés elegir hasta {MAX_AREAS_INTERES} áreas de interés."
            )
        return areas

    def update(self, usuario, validated_data):
        areas = validated_data.pop("areas_interes", None)
        usuario = super().update(usuario, validated_data)
        if areas is not None:
            usuario.areas_interes.set(areas)
        return usuario


class OpcionesPerfilSerializer(serializers.Serializer):
    """Lo que necesita el formulario del perfil de la app."""

    localidades = LocalidadSerializer(many=True)
    areas = AreaEstudioSerializer(many=True)
    rangos_etarios = OpcionSerializer(
        many=True, help_text="Sin «Prefiero no decirlo» (valor vacío)."
    )
    max_areas_interes = serializers.IntegerField()
    frase_confirmacion = serializers.CharField(
        help_text="Lo que hay que escribir para eliminar la cuenta."
    )


class FotoSerializer(serializers.Serializer):
    foto = serializers.FileField(
        help_text="JPG, PNG, WebP o GIF, hasta 5 MB. Se recorta cuadrada."
    )


class EliminarCuentaSerializer(serializers.Serializer):
    confirmacion = serializers.CharField(allow_blank=True)
    contrasena = serializers.CharField(
        allow_blank=True, required=False, default="",
        help_text="Solo si la cuenta tiene contraseña.",
    )


class ContrasenaSerializer(serializers.Serializer):
    """Solo para la documentación: la validación es la del sitio."""

    actual = serializers.CharField(
        required=False, help_text="Solo si `tiene_contrasena` es true."
    )
    nueva = serializers.CharField()
    repetida = serializers.CharField()


class CambioContrasenaSerializer(serializers.Serializer):
    mensaje = serializers.CharField()
    perfil = PerfilSerializer()
