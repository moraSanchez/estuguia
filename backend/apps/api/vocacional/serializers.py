"""Serializers del test vocacional: cuestionario, resultado e historial."""
from rest_framework import serializers

from apps.vocacional.ia.contexto import MODALIDADES, TURNOS


# ---------------------------------------------------------------------
# Cuestionario
# ---------------------------------------------------------------------
class PreguntaSerializer(serializers.Serializer):
    indice = serializers.IntegerField(help_text="Posición en `respuestas`.")
    texto = serializers.CharField()


class OpcionTestSerializer(serializers.Serializer):
    valor = serializers.CharField()
    etiqueta = serializers.CharField()


class OpcionEscalaSerializer(serializers.Serializer):
    valor = serializers.IntegerField()
    etiqueta = serializers.CharField()


class CuestionarioSerializer(serializers.Serializer):
    version = serializers.IntegerField(
        allow_null=True,
        help_text="Se devuelve igual al responder (null: cuestionario de "
                  "referencia).",
    )
    total = serializers.IntegerField()
    bloques = serializers.ListField(
        child=serializers.ListField(child=PreguntaSerializer())
    )
    escala = OpcionEscalaSerializer(many=True)
    turnos = OpcionTestSerializer(many=True)
    modalidades = OpcionTestSerializer(many=True)
    ia_restantes = serializers.IntegerField()
    limite_ia = serializers.IntegerField()
    whatsapp_orientacion = serializers.CharField()


class RespuestasTestSerializer(serializers.Serializer):
    version = serializers.IntegerField(allow_null=True)
    respuestas = serializers.ListField(
        child=serializers.IntegerField(),
        help_text="Un valor de 1 a 5 por pregunta, en orden.",
    )
    gusta = serializers.CharField(required=False, allow_blank=True,
                                  default="")
    evitar = serializers.CharField(required=False, allow_blank=True,
                                   default="")
    zona = serializers.CharField(required=False, allow_blank=True,
                                 default="")
    turno = serializers.ChoiceField(choices=TURNOS, required=False,
                                    allow_blank=True, default="")
    modalidad = serializers.ChoiceField(choices=MODALIDADES, required=False,
                                        allow_blank=True, default="")


class FichaInvitadaSerializer(serializers.Serializer):
    ficha = serializers.CharField(
        help_text="La `ficha` firmada que devolvió el resultado."
    )


# ---------------------------------------------------------------------
# Resultado
# ---------------------------------------------------------------------
class _InstitutoSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="pk")
    nombre = serializers.CharField()


class _CarreraSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="pk")
    nombre = serializers.CharField()
    instituto = _InstitutoSerializer()


class DimensionSerializer(serializers.Serializer):
    letra = serializers.CharField()
    nombre = serializers.CharField()
    le_gusta = serializers.CharField()
    puntaje = serializers.IntegerField()
    destacada = serializers.BooleanField(
        help_text="Es una letra del código."
    )


class AreaAfinSerializer(serializers.Serializer):
    area_id = serializers.IntegerField()
    nombre = serializers.CharField()
    codigo = serializers.CharField()
    afinidad = serializers.IntegerField()
    por_que = serializers.CharField()


class CarreraRecomendadaSerializer(serializers.Serializer):
    carrera = _CarreraSerializer()
    motivo = serializers.CharField()
    publicada = serializers.BooleanField(
        help_text="false: «En revisión», sin ficha."
    )
    area_id = serializers.IntegerField(allow_null=True)
    area = serializers.CharField()
    modalidades = serializers.ListField(child=serializers.CharField())
    turnos = serializers.ListField(child=serializers.CharField())


class ResultadoSerializer(serializers.Serializer):
    codigo = serializers.CharField()
    puntajes = serializers.DictField(child=serializers.IntegerField())
    dimensiones = DimensionSerializer(many=True)
    es_ia = serializers.BooleanField()
    titulo = serializers.CharField()
    resumen = serializers.CharField()
    fortalezas = serializers.ListField(child=serializers.CharField())
    proximos_pasos = serializers.ListField(child=serializers.CharField())
    areas = AreaAfinSerializer(many=True)
    carreras = CarreraRecomendadaSerializer(many=True)
    turno = serializers.CharField(help_text="Preferencia para el buscador.")
    modalidad = serializers.CharField(
        help_text="Preferencia para el buscador."
    )


class ResultadoTestSerializer(serializers.Serializer):
    id = serializers.IntegerField(
        allow_null=True, help_text="null si no hay sesión (no se guarda)."
    )
    fecha = serializers.DateTimeField()
    guardado = serializers.BooleanField()
    ficha = serializers.CharField(
        allow_null=True,
        help_text="Solo sin sesión: guardarla para regenerar el análisis.",
    )
    puede_regenerar = serializers.BooleanField(
        help_text="El resultado no tiene análisis con IA."
    )
    ia_restantes = serializers.IntegerField()
    whatsapp_orientacion = serializers.CharField()
    resultado = ResultadoSerializer()


class RegeneracionSerializer(serializers.Serializer):
    regenerado = serializers.BooleanField()
    mensaje = serializers.CharField(allow_blank=True)
    tipo = serializers.CharField(help_text="`exito` o `info`.")
    test = ResultadoTestSerializer()


class ResultadoHistorialSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="pk")
    fecha = serializers.DateTimeField()
    codigo = serializers.CharField()
    areas_texto = serializers.CharField()
    con_ia = serializers.BooleanField()
