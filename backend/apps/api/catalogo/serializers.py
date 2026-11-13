"""Serializers de solo lectura del catálogo académico.

- Listados: datos resumidos para las tarjetas de resultados.
- Fichas: todo lo que pide la RF05 (sedes, título, duración, modalidad,
  turnos, requisitos, fechas de inscripción, fuente y verificación).
"""
from rest_framework import serializers

from django.utils import timezone

from apps.catalogo.models import (
    PLAZO_VERIFICACION,
    AreaEstudio,
    Carrera,
    Instituto,
    Localidad,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)
from apps.trazabilidad.models import FuenteDato


def pendiente_de_actualizacion(verificado_en):
    """RF18: True si el dato nunca se verificó o superó el plazo."""
    if verificado_en is None:
        return True
    return timezone.now() - verificado_en > PLAZO_VERIFICACION


# ---------------------------------------------------------------------
# Tablas de referencia (filtros y perfil)
# ---------------------------------------------------------------------
class LocalidadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Localidad
        fields = ["id", "nombre", "partido", "provincia"]


class AreaEstudioSerializer(serializers.ModelSerializer):
    class Meta:
        model = AreaEstudio
        fields = ["id", "nombre", "codigo_riasec"]


class FuenteDatoSerializer(serializers.ModelSerializer):
    tipo_nombre = serializers.CharField(
        source="get_tipo_display", read_only=True
    )

    class Meta:
        model = FuenteDato
        fields = ["tipo", "tipo_nombre", "url_o_documento", "fecha_obtencion"]


# ---------------------------------------------------------------------
# Piezas de las fichas
# ---------------------------------------------------------------------
class SedeSerializer(serializers.ModelSerializer):
    localidad = LocalidadSerializer()

    class Meta:
        model = Sede
        fields = ["id", "direccion", "localidad", "lat", "lng"]


class OfertaSedeSerializer(serializers.ModelSerializer):
    sede = SedeSerializer()
    modalidad_nombre = serializers.CharField(
        source="get_modalidad_display", read_only=True
    )

    class Meta:
        model = OfertaSede
        fields = ["id", "sede", "modalidad", "modalidad_nombre", "turnos"]


class PeriodoInscripcionSerializer(serializers.ModelSerializer):
    abierto = serializers.SerializerMethodField(
        help_text="True si hoy está dentro del período."
    )
    fuente = FuenteDatoSerializer()

    class Meta:
        model = PeriodoInscripcion
        fields = [
            "id",
            "ciclo_lectivo",
            "fecha_inicio",
            "fecha_fin",
            "abierto",
            "fuente",
        ]

    def get_abierto(self, periodo) -> bool:
        hoy = timezone.localdate()
        return periodo.fecha_inicio <= hoy <= periodo.fecha_fin


class InstitutoResumenSerializer(serializers.ModelSerializer):
    gestion_nombre = serializers.CharField(
        source="get_gestion_display", read_only=True
    )

    class Meta:
        model = Instituto
        fields = [
            "id",
            "nombre",
            "gestion",
            "gestion_nombre",
            "convenio_activo",
        ]


class InstitutoContactoSerializer(InstitutoResumenSerializer):
    """Instituto con canales oficiales de contacto (RF11)."""

    class Meta(InstitutoResumenSerializer.Meta):
        fields = InstitutoResumenSerializer.Meta.fields + [
            "sitio_web",
            "email_contacto",
            "telefono",
            "redes_sociales",
        ]


# ---------------------------------------------------------------------
# Carreras
# ---------------------------------------------------------------------
class CarreraListaSerializer(serializers.ModelSerializer):
    instituto = InstitutoResumenSerializer()
    area = AreaEstudioSerializer()
    modalidades = serializers.SerializerMethodField()
    localidades = serializers.SerializerMethodField()
    pendiente_de_actualizacion = serializers.BooleanField(
        read_only=True, help_text="RF18: dato sin verificar hace 6 meses."
    )

    class Meta:
        model = Carrera
        fields = [
            "id",
            "nombre",
            "titulo",
            "duracion_anios",
            "area",
            "instituto",
            "modalidades",
            "localidades",
            "pendiente_de_actualizacion",
        ]

    # Usan las ofertas precargadas (prefetch_related) por la vista.
    def get_modalidades(self, carrera) -> list[str]:
        return sorted({o.modalidad for o in carrera.ofertas.all()})

    def get_localidades(self, carrera) -> list[str]:
        return sorted(
            {o.sede.localidad.nombre for o in carrera.ofertas.all()}
        )


class CarreraFichaSerializer(serializers.ModelSerializer):
    instituto = InstitutoContactoSerializer()
    area = AreaEstudioSerializer()
    ofertas = OfertaSedeSerializer(many=True)
    periodos_inscripcion = PeriodoInscripcionSerializer(many=True)
    fuente = FuenteDatoSerializer()
    pendiente_de_actualizacion = serializers.BooleanField(
        read_only=True, help_text="RF18: dato sin verificar hace 6 meses."
    )

    class Meta:
        model = Carrera
        fields = [
            "id",
            "nombre",
            "titulo",
            "duracion_anios",
            "requisitos",
            "area",
            "instituto",
            "ofertas",
            "periodos_inscripcion",
            "fuente",
            "verificado_en",
            "pendiente_de_actualizacion",
        ]


class CarreraEnInstitutoSerializer(serializers.ModelSerializer):
    area = AreaEstudioSerializer()

    class Meta:
        model = Carrera
        fields = ["id", "nombre", "titulo", "duracion_anios", "area"]


# ---------------------------------------------------------------------
# Institutos
# ---------------------------------------------------------------------
class InstitutoListaSerializer(InstitutoResumenSerializer):
    cantidad_carreras = serializers.IntegerField(
        read_only=True, help_text="Carreras publicadas."
    )
    localidades = serializers.SerializerMethodField()

    class Meta(InstitutoResumenSerializer.Meta):
        fields = InstitutoResumenSerializer.Meta.fields + [
            "cantidad_carreras",
            "localidades",
        ]

    def get_localidades(self, instituto) -> list[str]:
        return sorted({s.localidad.nombre for s in instituto.sedes.all()})


class InstitutoFichaSerializer(InstitutoContactoSerializer):
    sedes = SedeSerializer(many=True)
    carreras = CarreraEnInstitutoSerializer(
        source="carreras_publicadas", many=True
    )
    pendiente_de_actualizacion = serializers.SerializerMethodField()

    class Meta(InstitutoContactoSerializer.Meta):
        fields = InstitutoContactoSerializer.Meta.fields + [
            "cue",
            "sedes",
            "carreras",
            "verificado_en",
            "pendiente_de_actualizacion",
        ]

    def get_pendiente_de_actualizacion(self, instituto) -> bool:
        return pendiente_de_actualizacion(instituto.verificado_en)
