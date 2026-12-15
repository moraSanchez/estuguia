"""Serializers de «Mis favoritos» y «Mis consultas» (RF09, RF10)."""
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalogo.models import Carrera
from apps.interacciones import services as interacciones_services
from apps.interacciones.models import Favorito, Lead, MensajeLead


class ReferenciaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()


class CarreraDeCuentaSerializer(serializers.ModelSerializer):
    """Carrera de un favorito o de una solicitud."""

    instituto = ReferenciaSerializer()
    area = ReferenciaSerializer(allow_null=True)
    publicada = serializers.SerializerMethodField(
        help_text="False si se dio de baja: la ficha ya no se puede abrir."
    )

    class Meta:
        model = Carrera
        fields = ["id", "nombre", "instituto", "area", "publicada"]
        read_only_fields = fields

    def get_publicada(self, carrera) -> bool:
        return carrera.estado == Carrera.Estado.PUBLICADA


class FavoritoSerializer(serializers.ModelSerializer):
    carrera = CarreraDeCuentaSerializer()

    class Meta:
        model = Favorito
        fields = ["id", "fecha", "carrera"]
        read_only_fields = fields


class _EstadoLeadSerializer(serializers.ModelSerializer):
    carrera = CarreraDeCuentaSerializer()
    estado_nombre = serializers.CharField(
        source="get_estado_display", read_only=True
    )


class SolicitudSerializer(_EstadoLeadSerializer):
    """Una solicitud de información de «Mis favoritos»."""

    class Meta:
        model = Lead
        fields = [
            "id", "carrera", "estado", "estado_nombre",
            "consentimiento_en", "revocado_en",
        ]
        read_only_fields = fields


class SolicitudRevocadaSerializer(serializers.Serializer):
    revocado = serializers.BooleanField(
        help_text="False si el permiso ya estaba revocado."
    )
    solicitud = SolicitudSerializer()


class ConsultaListaSerializer(_EstadoLeadSerializer):
    """Una conversación del listado de «Mis consultas»."""

    sin_leer = serializers.IntegerField(read_only=True)
    cantidad_mensajes = serializers.IntegerField(read_only=True)
    ultima_actividad = serializers.DateTimeField(read_only=True)

    class Meta:
        model = Lead
        fields = [
            "id", "carrera", "estado", "estado_nombre",
            "consentimiento_en", "sin_leer", "cantidad_mensajes",
            "ultima_actividad",
        ]
        read_only_fields = fields


class MensajeSerializer(serializers.ModelSerializer):
    propio = serializers.SerializerMethodField(
        help_text="True si lo escribió la persona (va a la derecha)."
    )

    class Meta:
        model = MensajeLead
        fields = ["id", "propio", "cuerpo", "creado_en", "leido_en"]
        read_only_fields = fields

    def get_propio(self, mensaje) -> bool:
        return mensaje.remitente_tipo == MensajeLead.Remitente.ESTUDIANTE


class ConsultaDetalleSerializer(_EstadoLeadSerializer):
    """El hilo de una consulta con sus mensajes."""

    hilo_abierto = serializers.SerializerMethodField(
        help_text="Se pueden escribir mensajes nuevos."
    )
    mensajes = serializers.SerializerMethodField()

    class Meta:
        model = Lead
        fields = [
            "id", "carrera", "estado", "estado_nombre",
            "consentimiento_en", "revocado_en", "visto_en", "cerrado_en",
            "hilo_abierto", "mensajes",
        ]
        read_only_fields = fields

    def get_hilo_abierto(self, lead) -> bool:
        return interacciones_services.hilo_abierto(lead)

    @extend_schema_field(MensajeSerializer(many=True))
    def get_mensajes(self, lead):
        mensajes = self.context.get("mensajes", [])
        return MensajeSerializer(mensajes, many=True).data


class MensajeNuevoSerializer(serializers.Serializer):
    # Las reglas (vacío, largo máximo) las valida el servicio, para
    # devolver los mismos textos que la web.
    cuerpo = serializers.CharField(allow_blank=True, trim_whitespace=False)


class ConsultaCerradaSerializer(serializers.Serializer):
    cerrada = serializers.BooleanField(
        help_text="False si la consulta ya estaba cerrada."
    )
    consulta = ConsultaDetalleSerializer()
