"""Serializers de la Comunidad para la app (decisión 04)."""
from rest_framework import serializers
from rest_framework.reverse import reverse

from apps.api.catalogo.serializers import OpcionSerializer
from apps.comunidad.models import alias


class _InstitutoResenaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()


def _url_foto(autor, request):
    if not autor.tiene_avatar:
        return None
    url = reverse("api:comunidad:foto_autor", args=[autor.pk],
                  request=request)
    return f"{url}?v={autor.avatar_version}"


class RespuestaComunidadSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    autor = serializers.SerializerMethodField(
        help_text="Alias público («Lucía M.»), nunca el nombre completo."
    )
    autor_foto = serializers.SerializerMethodField(
        help_text="URL de su foto de perfil; null si no tiene."
    )
    relacion = serializers.CharField()
    relacion_nombre = serializers.CharField(source="get_relacion_display")
    texto = serializers.CharField()
    estado = serializers.CharField(
        help_text="`pendiente` solo le aparece a su autor."
    )
    creada_en = serializers.DateTimeField()

    def get_autor(self, respuesta) -> str:
        return alias(respuesta.autor)

    def get_autor_foto(self, respuesta) -> str | None:
        return _url_foto(respuesta.autor, self.context.get("request"))


class PublicacionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    tipo = serializers.CharField(help_text="`consulta` o `resena`.")
    categoria = serializers.CharField(help_text="Vacía en las reseñas.")
    categoria_nombre = serializers.CharField(source="get_categoria_display")
    relacion = serializers.CharField()
    relacion_nombre = serializers.CharField(source="get_relacion_display")
    autor = serializers.SerializerMethodField(
        help_text="Alias público («Lucía M.»), nunca el nombre completo."
    )
    autor_foto = serializers.SerializerMethodField(
        help_text="URL de su foto de perfil; null si no tiene."
    )
    titulo = serializers.CharField()
    texto = serializers.CharField()
    instituto = _InstitutoResenaSerializer(allow_null=True)
    puntaje = serializers.IntegerField(allow_null=True)
    estado = serializers.CharField(
        help_text="`publicada` o, solo para su autor, `pendiente`."
    )
    creada_en = serializers.DateTimeField()
    cantidad_votos = serializers.IntegerField()
    votada = serializers.SerializerMethodField()
    es_propia = serializers.SerializerMethodField()
    respuestas = RespuestaComunidadSerializer(
        source="respuestas_visibles", many=True
    )

    def get_autor(self, publicacion) -> str:
        return alias(publicacion.autor)

    def get_autor_foto(self, publicacion) -> str | None:
        return _url_foto(publicacion.autor, self.context.get("request"))

    def get_votada(self, publicacion) -> bool:
        return publicacion.pk in self.context.get("votadas", set())

    def get_es_propia(self, publicacion) -> bool:
        usuario = self.context.get("usuario")
        return bool(usuario and usuario.is_authenticated
                    and publicacion.autor_id == usuario.pk)


class FiltrosComunidadSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True, default="")
    categoria = serializers.CharField(
        required=False, allow_blank=True, default=""
    )
    orden = serializers.CharField(
        required=False, allow_blank=True, default="recientes"
    )


class OpcionesComunidadSerializer(serializers.Serializer):
    categorias = OpcionSerializer(
        many=True, help_text="Chips de la lista: «Todas» y «Reseñas» incl."
    )
    categorias_consulta = OpcionSerializer(
        many=True, help_text="Las del formulario (solo consultas)."
    )
    ordenes = OpcionSerializer(many=True)
    tipos = OpcionSerializer(many=True)
    relaciones = OpcionSerializer(many=True)
    institutos = _InstitutoResenaSerializer(
        many=True, help_text="Los que se pueden reseñar."
    )
    temas_populares = serializers.ListField(child=serializers.CharField())
    minimo_caracteres = serializers.IntegerField()


class NuevaPublicacionSerializer(serializers.Serializer):
    """Lo que manda el formulario «Crear consulta» / «Escribir reseña»."""

    tipo = serializers.CharField()
    categoria = serializers.CharField(required=False, allow_blank=True,
                                      default="")
    instituto_id = serializers.IntegerField(required=False, allow_null=True,
                                            default=None)
    puntaje = serializers.IntegerField(required=False, allow_null=True,
                                       default=None)
    titulo = serializers.CharField(allow_blank=True, max_length=120)
    texto = serializers.CharField(allow_blank=True)
    relacion = serializers.CharField(allow_blank=True)
    normas = serializers.BooleanField(
        help_text="Acepta las normas de la comunidad: tiene que ser true."
    )

    def validate_normas(self, valor):
        if not valor:
            raise serializers.ValidationError("Este campo es requerido.")
        return valor


class NuevaRespuestaSerializer(serializers.Serializer):
    texto = serializers.CharField(allow_blank=True)
    relacion = serializers.CharField(allow_blank=True)


class VotoSerializer(serializers.Serializer):
    votada = serializers.BooleanField()
    cantidad_votos = serializers.IntegerField()


class DenunciaSerializer(serializers.Serializer):
    nueva = serializers.BooleanField()
    mensaje = serializers.CharField()


class AporteEnviadoSerializer(serializers.Serializer):
    """Respuesta de publicar o responder: el aviso y la publicación."""

    mensaje = serializers.CharField()
    publicacion = PublicacionSerializer()


class PaginaPublicacionesSerializer(serializers.Serializer):
    """Una página de 10 publicaciones (formato de `PageNumberPagination`)."""

    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = PublicacionSerializer(many=True)
