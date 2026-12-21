"""Serializers de la Comunidad para la app (decisión 04)."""
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.reverse import reverse

from apps.api.catalogo.serializers import OpcionSerializer
from apps.comunidad.models import alias


class _InstitutoResenaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()


class _CarreraVinculadaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()


class _CarreraConsultaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()
    instituto_id = serializers.IntegerField()


class AdjuntoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()
    tipo_contenido = serializers.CharField(
        help_text="`image/webp` o `application/pdf`."
    )
    es_imagen = serializers.BooleanField()
    url = serializers.SerializerMethodField(
        help_text="GET con el mismo token: devuelve el archivo."
    )

    def get_url(self, adjunto) -> str:
        return reverse("api:comunidad:adjunto", args=[adjunto.pk],
                       request=self.context.get("request"))


def _usuario_id(contexto):
    usuario = contexto.get("usuario")
    return usuario.pk if usuario and usuario.is_authenticated else None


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
    es_propia = serializers.SerializerMethodField(
        help_text="La escribió quien pide: la puede editar o eliminar."
    )
    ya_denunciada = serializers.SerializerMethodField(
        help_text="Quien pide ya la denunció."
    )

    def get_autor(self, respuesta) -> str:
        return alias(respuesta.autor)

    def get_autor_foto(self, respuesta) -> str | None:
        return _url_foto(respuesta.autor, self.context.get("request"))

    def get_es_propia(self, respuesta) -> bool:
        usuario_id = _usuario_id(self.context)
        return usuario_id is not None and respuesta.autor_id == usuario_id

    def get_ya_denunciada(self, respuesta) -> bool:
        return respuesta.pk in self.context.get(
            "respuestas_denunciadas", set()
        )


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
    instituto = _InstitutoResenaSerializer(
        allow_null=True,
        help_text="El reseñado, o el vinculado a la consulta (con la "
                  "carrera, el que la dicta).",
    )
    carrera = _CarreraVinculadaSerializer(
        allow_null=True, help_text="Solo en consultas; null si no tiene."
    )
    adjunto = serializers.SerializerMethodField(
        help_text="Imagen o PDF; null si no tiene."
    )
    puntaje = serializers.IntegerField(allow_null=True)
    estado = serializers.CharField(
        help_text="`publicada` o, solo para su autor, `pendiente`."
    )
    creada_en = serializers.DateTimeField()
    cantidad_votos = serializers.IntegerField()
    votada = serializers.SerializerMethodField()
    es_propia = serializers.SerializerMethodField()
    guardada = serializers.SerializerMethodField(
        help_text="Quien pide la guardó."
    )
    ya_denunciada = serializers.SerializerMethodField(
        help_text="Quien pide ya la denunció."
    )
    respuestas = RespuestaComunidadSerializer(
        source="respuestas_visibles", many=True
    )

    def get_autor(self, publicacion) -> str:
        return alias(publicacion.autor)

    def get_autor_foto(self, publicacion) -> str | None:
        return _url_foto(publicacion.autor, self.context.get("request"))

    @extend_schema_field(AdjuntoSerializer(allow_null=True))
    def get_adjunto(self, publicacion):
        adjunto = getattr(publicacion, "adjunto", None)
        if adjunto is None:
            return None
        return AdjuntoSerializer(adjunto, context=self.context).data

    def get_guardada(self, publicacion) -> bool:
        return publicacion.pk in self.context.get("guardadas", set())

    def get_ya_denunciada(self, publicacion) -> bool:
        return publicacion.pk in self.context.get("denunciadas", set())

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
    publicacion = serializers.IntegerField(
        required=False, min_value=1, default=None
    )


# Largo del extracto de la respuesta en la lista de notificaciones.
LARGO_EXTRACTO = 120


class NotificacionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    publicacion_id = serializers.IntegerField()
    publicacion_titulo = serializers.CharField(source="publicacion.titulo")
    respuesta_id = serializers.IntegerField()
    actor = serializers.SerializerMethodField(
        help_text="Alias de quien respondió («Lucía M.»)."
    )
    extracto = serializers.SerializerMethodField(
        help_text=f"Comienzo de la respuesta (hasta {LARGO_EXTRACTO} "
                  "caracteres)."
    )
    leida = serializers.BooleanField()
    creada_en = serializers.DateTimeField()

    def get_actor(self, notificacion) -> str:
        return alias(notificacion.actor)

    def get_extracto(self, notificacion) -> str:
        texto = " ".join(notificacion.respuesta.texto.split())
        if len(texto) <= LARGO_EXTRACTO:
            return texto
        return texto[:LARGO_EXTRACTO - 1].rstrip() + "…"


class PaginaNotificacionesSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = NotificacionSerializer(many=True)


class SinLeerSerializer(serializers.Serializer):
    sin_leer = serializers.IntegerField(
        help_text="Para el punto rojo de «Comunidad»."
    )


class NotificacionLeidaSerializer(SinLeerSerializer):
    publicacion_id = serializers.IntegerField(
        help_text="Abrir con `publicaciones/?publicacion=<id>`."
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
    institutos_consulta = _InstitutoResenaSerializer(
        many=True, help_text="Los que se pueden vincular a una consulta "
                             "(con carreras publicadas)."
    )
    carreras_consulta = _CarreraConsultaSerializer(
        many=True, help_text="Carreras publicadas para vincular a una "
                             "consulta, con su instituto."
    )
    temas_populares = serializers.ListField(child=serializers.CharField())
    minimo_caracteres = serializers.IntegerField(
        help_text="Mínimo del detalle al publicar (igual que el sitio)."
    )
    motivos_denuncia = serializers.ListField(
        child=serializers.CharField(),
        help_text="Valores válidos de `motivo` al denunciar.",
    )
    filtro_guardadas = serializers.CharField(
        help_text="Valor de `categoria` para listar las guardadas (con "
                  "sesión)."
    )


class NuevaPublicacionSerializer(serializers.Serializer):
    """Lo que manda el formulario «Crear consulta» / «Escribir reseña»."""

    tipo = serializers.CharField()
    categoria = serializers.CharField(required=False, allow_blank=True,
                                      default="")
    instituto_id = serializers.IntegerField(
        required=False, allow_null=True, default=None,
        help_text="Reseña: el instituto reseñado (obligatorio). Consulta: "
                  "opcional, uno de `institutos_consulta`.",
    )
    carrera_id = serializers.IntegerField(
        required=False, allow_null=True, default=None,
        help_text="Solo consultas, opcional: una de `carreras_consulta`. "
                  "Vincula también su instituto.",
    )
    puntaje = serializers.IntegerField(required=False, allow_null=True,
                                       default=None)
    titulo = serializers.CharField(allow_blank=True, max_length=120)
    texto = serializers.CharField(allow_blank=True)
    relacion = serializers.CharField(allow_blank=True)
    normas = serializers.BooleanField(
        help_text="Acepta las normas de la comunidad: tiene que ser true."
    )
    adjunto = serializers.FileField(
        required=False, allow_null=True, default=None,
        help_text="Solo en multipart: imagen JPG, PNG o WebP, o PDF, hasta "
                  "10 MB.",
    )

    def validate_normas(self, valor):
        if not valor:
            raise serializers.ValidationError("Este campo es requerido.")
        return valor


class EditarPublicacionSerializer(serializers.Serializer):
    """Cambios del autor. Lo que no se manda queda como estaba."""

    titulo = serializers.CharField(required=False, allow_blank=True,
                                   max_length=120)
    texto = serializers.CharField(required=False, allow_blank=True)
    categoria = serializers.CharField(
        required=False, allow_blank=True,
        help_text="Solo consultas; las reseñas la ignoran.",
    )
    adjunto = serializers.FileField(
        required=False, allow_null=True, default=None,
        help_text="Solo en multipart: reemplaza el archivo actual.",
    )
    quitar_adjunto = serializers.BooleanField(required=False, default=False)


class NuevaRespuestaSerializer(serializers.Serializer):
    texto = serializers.CharField(allow_blank=True)
    relacion = serializers.CharField(allow_blank=True)


class EditarRespuestaSerializer(serializers.Serializer):
    texto = serializers.CharField(allow_blank=True)


class NuevaDenunciaSerializer(serializers.Serializer):
    motivo = serializers.CharField(
        required=False, allow_blank=True, default="",
        help_text="Uno de `motivos_denuncia`.",
    )
    detalle = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=150,
        help_text="Opcional: se suma al motivo.",
    )


class GuardadaSerializer(serializers.Serializer):
    guardada = serializers.BooleanField()


class MensajeSerializer(serializers.Serializer):
    mensaje = serializers.CharField()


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
