"""Serializers del panel del equipo (app Android)."""
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.api.catalogo.serializers import OpcionSerializer
from apps.catalogo import selectors as catalogo_selectors
from apps.catalogo.selectors import etiqueta_sede, sedes_de_instituto
from apps.comunidad import selectors as comunidad_selectors
from apps.comunidad.models import alias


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


# ---------------------------------------------------------------------
# Moderación de la comunidad
# ---------------------------------------------------------------------
class _AporteModeracionSerializer(serializers.Serializer):
    """Lo común a publicaciones y respuestas en el panel."""

    id = serializers.IntegerField()
    texto = serializers.CharField()
    autor = serializers.SerializerMethodField(
        help_text="Alias público («Lucía M.»)."
    )
    autor_email = serializers.EmailField(
        source="autor.email", help_text="Solo lo ve el equipo, como en la web."
    )
    relacion_nombre = serializers.CharField(source="get_relacion_display")
    creada_en = serializers.DateTimeField()

    def get_autor(self, objeto) -> str:
        return alias(objeto.autor)


class DenunciaPendienteSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    motivo = serializers.CharField(help_text="Vacío si no se indicó.")
    creada_en = serializers.DateTimeField()


class PublicacionModeracionSerializer(_AporteModeracionSerializer):
    titulo = serializers.CharField()
    tipo = serializers.CharField(help_text="`consulta` o `resena`.")
    tipo_nombre = serializers.CharField(source="get_tipo_display")
    categoria_nombre = serializers.CharField(
        source="get_categoria_display", help_text="Vacía en las reseñas."
    )
    estado = serializers.CharField(
        help_text="`pendiente`, `publicada`, `rechazada` u `oculta`."
    )
    estado_nombre = serializers.CharField(source="get_estado_display")
    instituto = serializers.CharField(
        source="instituto.nombre", allow_null=True, default=None
    )
    puntaje = serializers.IntegerField(allow_null=True)
    moderada_por = serializers.SerializerMethodField()
    denuncias = DenunciaPendienteSerializer(
        source="denuncias_pendientes", many=True,
        help_text="Solo las que falta revisar.",
    )
    acciones = serializers.SerializerMethodField(
        help_text="Botones para mostrar, en orden: `publicar`, `rechazar`, "
                  "`ocultar`, `desestimar`, `eliminar`."
    )

    def get_moderada_por(self, publicacion) -> str | None:
        admin = publicacion.moderada_por
        return (admin.nombre or admin.email) if admin else None

    def get_acciones(self, publicacion) -> list[str]:
        return comunidad_selectors.acciones_publicacion(publicacion)


class RespuestaModeracionSerializer(_AporteModeracionSerializer):
    publicacion_titulo = serializers.CharField(source="publicacion.titulo")


class FiltroPanelSerializer(serializers.Serializer):
    valor = serializers.CharField()
    etiqueta = serializers.CharField()
    cantidad = serializers.IntegerField(
        allow_null=True,
        help_text="`null` en «Publicadas» y «Rechazadas», como la web.",
    )


class ModeracionSerializer(serializers.Serializer):
    """La pestaña Moderación completa, como `/panel/moderacion/`."""

    resumen = ResumenModeracionSerializer()
    filtro = serializers.CharField(help_text="El que se aplicó.")
    filtros = FiltroPanelSerializer(many=True)
    pagina = serializers.IntegerField()
    paginas = serializers.IntegerField()
    publicaciones = PublicacionModeracionSerializer(many=True)
    respuestas = RespuestaModeracionSerializer(
        many=True, help_text="Hasta 30 en moderación, la más antigua primero."
    )


class AccionPublicacionSerializer(serializers.Serializer):
    accion = serializers.CharField(
        help_text="`publicar`, `rechazar`, `ocultar`, `desestimar` (las "
                  "denuncias) o `eliminar`."
    )


class AccionRespuestaSerializer(serializers.Serializer):
    accion = serializers.CharField(
        help_text="`publicar`, `rechazar` o `eliminar`."
    )


class ModeracionHechaSerializer(serializers.Serializer):
    mensaje = serializers.CharField(help_text="El mismo texto que la web.")


# ---------------------------------------------------------------------
# Revisión del catálogo
# ---------------------------------------------------------------------
class CarreraRevisionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()
    titulo = serializers.CharField(help_text="Vacío si falta.")
    instituto = serializers.CharField(source="instituto.nombre")
    fuente = serializers.CharField(
        source="fuente.url_o_documento",
        help_text="URL o nombre del documento.",
    )
    estado = serializers.CharField(help_text="`borrador` o `publicada`.")
    faltan = serializers.ListField(
        child=serializers.CharField(),
        source="campos_faltantes_para_publicar",
        help_text="Datos que faltan para publicarla; vacía si está completa.",
    )
    accion = serializers.SerializerMethodField(
        help_text="Botón de la fila: `publicar`, `completar` o `revisar`. "
                  "Solo se seleccionan las de `publicar`."
    )

    def get_accion(self, carrera) -> str:
        return catalogo_selectors.accion_de_revision(carrera)


class RevisionCatalogoSerializer(serializers.Serializer):
    """La revisión del catálogo completa, como `/panel/`."""

    resumen = ResumenCatalogoSerializer()
    alertas = ResumenAlertasSerializer()
    moderacion_por_revisar = serializers.IntegerField(
        help_text="Contador de la pestaña Moderación."
    )
    estados = FiltroPanelSerializer(many=True)
    ordenes = OpcionSerializer(many=True)
    orden = serializers.CharField(help_text="El que se aplicó.")
    pagina = serializers.IntegerField()
    paginas = serializers.IntegerField()
    carreras = CarreraRevisionSerializer(many=True)


class PublicarCarrerasSerializer(serializers.Serializer):
    carreras = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2147483647),
        help_text="Ids de las carreras elegidas.",
    )


class MensajePanelSerializer(serializers.Serializer):
    nivel = serializers.CharField(help_text="`exito` o `aviso`.")
    texto = serializers.CharField(help_text="El mismo texto que la web.")


class PublicacionCarrerasSerializer(serializers.Serializer):
    mensajes = MensajePanelSerializer(many=True)


# ---------------------------------------------------------------------
# Editor de carreras
# ---------------------------------------------------------------------
class OpcionIdSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    etiqueta = serializers.CharField(source="__str__")


class FuenteEditorSerializer(OpcionIdSerializer):
    url_o_documento = serializers.CharField()


class OpcionesEditorSerializer(serializers.Serializer):
    """Las listas del editor, con los textos y el orden de la web."""

    areas = OpcionIdSerializer(many=True)
    fuentes = OpcionIdSerializer(many=True)
    tipos_fuente = OpcionSerializer(many=True)
    modalidades = OpcionSerializer(many=True)


class SedeEditorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    etiqueta = serializers.SerializerMethodField()

    def get_etiqueta(self, sede) -> str:
        return etiqueta_sede(sede)


class OfertaEditorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    sede = serializers.IntegerField(source="sede_id")
    modalidad = serializers.CharField()
    turnos = serializers.CharField(help_text="Vacío si falta.")


class PeriodoEditorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    ciclo_lectivo = serializers.IntegerField()
    fecha_inicio = serializers.DateField()
    fecha_fin = serializers.DateField()


class CarreraEditorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    instituto = serializers.CharField(source="instituto.nombre")
    nombre = serializers.CharField()
    titulo = serializers.CharField(help_text="Vacío si falta.")
    area = serializers.IntegerField(source="area_id", allow_null=True)
    duracion_anios = serializers.DecimalField(
        max_digits=3, decimal_places=1, allow_null=True
    )
    requisitos = serializers.CharField()
    fuente = FuenteEditorSerializer()
    estado = serializers.CharField(
        help_text="`borrador`, `publicada` o `dada_de_baja`."
    )
    estado_nombre = serializers.CharField(source="get_estado_display")
    verificado_en = serializers.DateTimeField(allow_null=True)
    faltan = serializers.ListField(
        child=serializers.CharField(),
        source="campos_faltantes_para_publicar",
        help_text="Datos que faltan para publicarla.",
    )
    sedes = serializers.SerializerMethodField(
        help_text="Las del instituto: las únicas que se pueden elegir."
    )
    ofertas = OfertaEditorSerializer(many=True)
    periodos = PeriodoEditorSerializer(
        many=True, source="periodos_inscripcion"
    )

    @extend_schema_field(SedeEditorSerializer(many=True))
    def get_sedes(self, carrera):
        return SedeEditorSerializer(
            sedes_de_instituto(carrera.instituto_id), many=True
        ).data


class _CambiosFilaSerializer(serializers.Serializer):
    id = serializers.IntegerField(
        required=False, allow_null=True, help_text="Sin `id`, es nueva."
    )
    quitar = serializers.BooleanField(required=False)


class CambiosOfertaSerializer(_CambiosFilaSerializer):
    sede = serializers.IntegerField(allow_null=True)
    modalidad = serializers.CharField(allow_blank=True)
    turnos = serializers.CharField(allow_blank=True)


class CambiosPeriodoSerializer(_CambiosFilaSerializer):
    ciclo_lectivo = serializers.CharField(allow_blank=True)
    fecha_inicio = serializers.CharField(
        allow_blank=True, help_text="`AAAA-MM-DD`."
    )
    fecha_fin = serializers.CharField(
        allow_blank=True, help_text="`AAAA-MM-DD`."
    )


class CambiosCarreraSerializer(serializers.Serializer):
    """Entrada del editor. Lo que no se manda no cambia.

    Acá solo se revisan los tipos; las reglas son las de
    ``CarreraEditorForm``, las mismas que las de la web.
    """

    nombre = serializers.CharField(allow_blank=True)
    titulo = serializers.CharField(allow_blank=True)
    area = serializers.IntegerField(allow_null=True)
    duracion_anios = serializers.CharField(
        allow_blank=True, allow_null=True, help_text="Ej.: `3` o `2.5`."
    )
    requisitos = serializers.CharField(allow_blank=True)
    fuente = serializers.IntegerField(allow_null=True)
    nueva_fuente_tipo = serializers.CharField(
        allow_blank=True,
        help_text="Con una fuente nueva, reemplaza a `fuente`.",
    )
    nueva_fuente_url = serializers.CharField(allow_blank=True)
    nueva_fuente_fecha = serializers.CharField(
        allow_blank=True, allow_null=True, help_text="`AAAA-MM-DD`."
    )
    publicar = serializers.BooleanField(
        help_text="Además de guardar, publicarla y verificarla hoy."
    )
    ofertas = CambiosOfertaSerializer(
        many=True,
        help_text="Solo las filas nuevas, cambiadas o a quitar, con todos "
                  "sus datos. Las demás no se tocan.",
    )
    periodos = CambiosPeriodoSerializer(
        many=True, help_text="Igual que `ofertas`."
    )


class CarreraGuardadaSerializer(serializers.Serializer):
    mensaje = serializers.CharField(help_text="El mismo texto que la web.")
    carrera = CarreraEditorSerializer()
