"""Serializers de solo lectura del catálogo académico.

- Listados: datos resumidos para las tarjetas de resultados.
- Fichas: todo lo que pide la RF05 (sedes, título, duración, modalidad,
  turnos, requisitos, fechas de inscripción, fuente y verificación).
"""
from drf_spectacular.utils import extend_schema_field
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
from apps.interacciones.models import Lead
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


class AreaConCantidadSerializer(AreaEstudioSerializer):
    """Área con la cantidad de carreras publicadas (filtros e inicio)."""

    cantidad = serializers.IntegerField(
        read_only=True, help_text="Carreras publicadas del área."
    )

    class Meta(AreaEstudioSerializer.Meta):
        fields = AreaEstudioSerializer.Meta.fields + ["cantidad"]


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
class UbicacionSerializer(serializers.Serializer):
    localidad = serializers.CharField()
    partido = serializers.CharField()


class _InsigniasMixin(serializers.Serializer):
    """RF13: insignias de popularidad que marca la vista con
    ``estadisticas.selectors.insignias``."""

    insignia_guardada = serializers.SerializerMethodField(
        help_text="«Más guardada esta semana»."
    )
    insignia_tendencia = serializers.SerializerMethodField(
        help_text="«En tendencia» en la zona de la persona."
    )

    def get_insignia_guardada(self, carrera) -> bool:
        return getattr(carrera, "insignia_guardada", False)

    def get_insignia_tendencia(self, carrera) -> bool:
        return getattr(carrera, "insignia_tendencia", False)


class CarreraListaSerializer(_InsigniasMixin, serializers.ModelSerializer):
    instituto = InstitutoResumenSerializer()
    area = AreaEstudioSerializer()
    modalidades = serializers.SerializerMethodField()
    localidades = serializers.SerializerMethodField()
    ubicacion = serializers.SerializerMethodField(
        help_text=(
            "Localidad y partido de la primera sede, como el encabezado "
            "de cada instituto en el buscador web. null sin sedes."
        )
    )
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
            "ubicacion",
            "pendiente_de_actualizacion",
            "insignia_guardada",
            "insignia_tendencia",
        ]

    # Usan las ofertas precargadas (prefetch_related) por la vista.
    def get_modalidades(self, carrera) -> list[str]:
        return sorted({o.modalidad for o in carrera.ofertas.all()})

    def get_localidades(self, carrera) -> list[str]:
        return sorted(
            {o.sede.localidad.nombre for o in carrera.ofertas.all()}
        )

    @extend_schema_field(UbicacionSerializer(allow_null=True))
    def get_ubicacion(self, carrera):
        oferta = next(iter(carrera.ofertas.all()), None)
        if oferta is None:
            return None
        localidad = oferta.sede.localidad
        return {"localidad": localidad.nombre, "partido": localidad.partido}


class LeadResumenSerializer(serializers.ModelSerializer):
    """Solicitud de información vigente de la persona (RF10)."""

    class Meta:
        model = Lead
        fields = ["id", "estado", "consentimiento_en"]
        read_only_fields = fields


class _InteresMixin(serializers.Serializer):
    """RF13 y RF10: datos que la vista agrega a las fichas."""

    interesados = serializers.SerializerMethodField(
        help_text=(
            "Carrera: personas que la guardaron; null si no supera el "
            "umbral. Instituto: personas que guardaron alguna de sus "
            "carreras publicadas, siempre el total (también 0)."
        )
    )
    umbral = serializers.SerializerMethodField(
        help_text="Mínimo de personas para mostrar el indicador."
    )
    acepta_leads = serializers.SerializerMethodField(
        help_text="Convenio vigente que habilita pedir información."
    )

    def get_interesados(self, objeto) -> int | None:
        return getattr(objeto, "interesados", None)

    def get_umbral(self, objeto) -> int:
        return getattr(objeto, "umbral", 0)

    def get_acepta_leads(self, objeto) -> bool:
        return getattr(objeto, "acepta_leads", False)


class CarreraFichaSerializer(
    _InsigniasMixin, _InteresMixin, serializers.ModelSerializer
):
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
            "insignia_guardada",
            "insignia_tendencia",
            "interesados",
            "umbral",
            "acepta_leads",
            "es_favorita",
            "lead_activo",
        ]

    es_favorita = serializers.SerializerMethodField(
        help_text="La persona logueada la guardó. false sin sesión."
    )
    lead_activo = serializers.SerializerMethodField(
        help_text="Solicitud de información vigente; null si no hay."
    )

    def get_es_favorita(self, carrera) -> bool:
        return getattr(carrera, "es_favorita", False)

    @extend_schema_field(LeadResumenSerializer(allow_null=True))
    def get_lead_activo(self, carrera):
        lead = getattr(carrera, "lead_activo", None)
        return LeadResumenSerializer(lead).data if lead else None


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


class InstitutoFichaSerializer(_InteresMixin, InstitutoContactoSerializer):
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
            "interesados",
            "umbral",
            "acepta_leads",
        ]

    def get_pendiente_de_actualizacion(self, instituto) -> bool:
        return pendiente_de_actualizacion(instituto.verificado_en)


# ---------------------------------------------------------------------
# Inicio, opciones del buscador y popularidad (app Android)
# ---------------------------------------------------------------------
class CarreraBreveSerializer(serializers.ModelSerializer):
    """Carrera en las listas del inicio (destacadas y popularidad)."""

    instituto = InstitutoResumenSerializer()
    area = AreaEstudioSerializer()
    guardadas_semana = serializers.SerializerMethodField(
        help_text="Personas que la guardaron en 7 días (solo «Más "
        "guardadas»)."
    )

    class Meta:
        model = Carrera
        fields = [
            "id",
            "nombre",
            "duracion_anios",
            "area",
            "instituto",
            "guardadas_semana",
        ]

    def get_guardadas_semana(self, carrera) -> int | None:
        return getattr(carrera, "guardadas_semana", None)


class ZonaSerializer(serializers.Serializer):
    nombre = serializers.CharField(
        help_text="Ej.: «CABA», «Morón» o «CABA y GBA»."
    )


class BurbujaSerializer(serializers.Serializer):
    texto = serializers.CharField(help_text="Lo que se busca al tocarla.")
    etiqueta = serializers.CharField(help_text="Lo que se muestra.")
    tono = serializers.ChoiceField(
        choices=["brand", "emerald", "indigo", "amber", "rose"],
        help_text="Color del «#».",
    )


class InicioSerializer(serializers.Serializer):
    """Respuesta de ``GET catalogo/inicio/`` (como la portada web)."""

    total_publicadas = serializers.IntegerField()
    burbujas = BurbujaSerializer(many=True)
    areas = AreaConCantidadSerializer(many=True)
    destacadas = CarreraBreveSerializer(many=True)
    mas_guardadas = CarreraBreveSerializer(many=True)
    en_tendencia = CarreraBreveSerializer(many=True)
    zona_tendencia = ZonaSerializer()
    contacto_email = serializers.CharField(
        help_text="Correo de contacto del pie de página (vacío si no hay)."
    )


class OpcionSerializer(serializers.Serializer):
    valor = serializers.CharField()
    etiqueta = serializers.CharField()


class GrupoFiltroSerializer(serializers.Serializer):
    nombre = serializers.CharField(help_text="Parámetro de la búsqueda.")
    titulo = serializers.CharField()
    opciones = OpcionSerializer(many=True)


class FiltrosSerializer(serializers.Serializer):
    """Respuesta de ``GET catalogo/filtros/``."""

    grupos = GrupoFiltroSerializer(many=True)
    areas = AreaConCantidadSerializer(many=True)
    ordenes = OpcionSerializer(many=True)


class TendenciasSerializer(serializers.Serializer):
    """Respuesta de ``GET catalogo/tendencias/``."""

    zona = ZonaSerializer()
    carreras = CarreraBreveSerializer(many=True)


# ---------------------------------------------------------------------
# Favoritos y solicitud de información desde la ficha (RF09, RF10)
# ---------------------------------------------------------------------
class FavoritoEstadoSerializer(serializers.Serializer):
    es_favorita = serializers.BooleanField()


class SolicitudInformacionSerializer(serializers.Serializer):
    consentimiento = serializers.BooleanField(
        help_text=(
            "Autorización expresa para compartir nombre y correo con el "
            "instituto. Tiene que ser true."
        )
    )
    consulta = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2000,
        help_text="Consulta opcional: queda como primer mensaje del hilo.",
    )


class SolicitudCreadaSerializer(serializers.Serializer):
    creado = serializers.BooleanField(
        help_text="false si ya había una solicitud vigente."
    )
    envio_simulado = serializers.BooleanField(
        help_text=(
            "true en modo desarrollo: la solicitud se registró, pero no "
            "salió ningún correo al instituto."
        )
    )
    lead = LeadResumenSerializer()
