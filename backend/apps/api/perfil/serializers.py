"""Serializer del perfil: se leen objetos completos y se escriben IDs.

- Lectura: ``localidad`` y ``areas_interes`` vienen con nombre y datos.
- Escritura: se mandan ``localidad_id`` y ``areas_interes_ids``.
"""
from rest_framework import serializers

from apps.api.catalogo.serializers import (
    AreaEstudioSerializer,
    LocalidadSerializer,
)
from apps.catalogo.models import AreaEstudio, Localidad
from apps.cuentas.models import Usuario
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
    consultas_sin_leer = serializers.SerializerMethodField(
        help_text="Respuestas de institutos sin leer («Mis consultas»)."
    )

    class Meta:
        model = Usuario
        fields = [
            "id",
            "email",
            "nombre",
            "rol",
            "localidad",
            "localidad_id",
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
            "consultas_sin_leer",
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
