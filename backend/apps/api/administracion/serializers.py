"""Serializers del panel del equipo (app Android)."""
from rest_framework import serializers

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


class FiltroModeracionSerializer(serializers.Serializer):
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
    filtros = FiltroModeracionSerializer(many=True)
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
