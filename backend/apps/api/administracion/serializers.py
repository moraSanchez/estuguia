"""Serializers del panel del equipo (app Android)."""
from rest_framework import serializers


class ResumenCatalogoSerializer(serializers.Serializer):
    borradores = serializers.IntegerField()
    publicadas = serializers.IntegerField()
    incompletas = serializers.IntegerField(
        help_text="Borradores sin área, título o duración."
    )
    listas_para_publicar = serializers.IntegerField(
        help_text="Borradores con los datos completos."
    )


class ResumenAlertasSerializer(serializers.Serializer):
    abiertas = serializers.IntegerField(
        help_text="Pendientes o con error de fuente."
    )
    altas = serializers.IntegerField(
        help_text="De las abiertas, las de prioridad alta."
    )


class ResumenModeracionSerializer(serializers.Serializer):
    pendientes = serializers.IntegerField()
    denunciadas = serializers.IntegerField()
    ocultas = serializers.IntegerField()
    respuestas = serializers.IntegerField()
    por_revisar = serializers.IntegerField(
        help_text="Pendientes + denunciadas + respuestas, como la web."
    )


class ResumenPanelSerializer(serializers.Serializer):
    catalogo = ResumenCatalogoSerializer()
    alertas = ResumenAlertasSerializer()
    moderacion = ResumenModeracionSerializer()
