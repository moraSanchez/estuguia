"""Comunidad: consultas, reseñas, respuestas, votos y denuncias.

Decisión 04 (docs/decisiones/04-comunidad.md). En la Propuesta v3.1 las
reseñas son de la Fase 2 y el foro de la Fase 3; el equipo decidió
incluirlos. Las reglas siguen la Sección 6.2:

- Solo usuarios registrados publican. Lo publicado desde el sitio se ve al
  instante; lo de la app pasa antes por moderación. Las respuestas se ven
  siempre al instante y el equipo solo revisa las denunciadas.
- Una reseña por usuario e instituto, con puntaje de 1 a 5.
- El autor declara su relación (aspirante, estudiante, egresado/a).
- Las denuncias ocultan el contenido al llegar al umbral, hasta revisión.
- Los institutos no pueden borrar ni modificar reseñas.
"""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Relacion(models.TextChoices):
    ASPIRANTE = "aspirante", "Aspirante"
    ESTUDIANTE = "estudiante", "Estudiante"
    EGRESADO = "egresado", "Egresado/a"


class Publicacion(models.Model):
    """Consulta del foro o reseña de un instituto."""

    class Tipo(models.TextChoices):
        CONSULTA = "consulta", "Consulta"
        RESENA = "resena", "Reseña"

    class Categoria(models.TextChoices):
        CURSADA = "cursada", "Cursada"
        SALIDA_LABORAL = "salida_laboral", "Salida laboral"
        INSCRIPCION = "inscripcion", "Inscripción"
        PROFESORADOS = "profesorados", "Profesorados"

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "En moderación"
        PUBLICADA = "publicada", "Publicada"
        RECHAZADA = "rechazada", "Rechazada"
        OCULTA = "oculta", "Oculta por denuncias"

    # En estos estados el autor la ve y la puede editar o eliminar.
    ESTADOS_GESTIONABLES = (Estado.PUBLICADA, Estado.PENDIENTE)

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="publicaciones",
    )
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    categoria = models.CharField(
        max_length=20, choices=Categoria.choices, blank=True,
        help_text="Solo para consultas.",
    )
    relacion = models.CharField(
        "relación con el tema", max_length=12, choices=Relacion.choices
    )
    titulo = models.CharField("título", max_length=120)
    texto = models.TextField()
    instituto = models.ForeignKey(
        "catalogo.Instituto",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="publicaciones",
        help_text="Obligatorio para reseñas; opcional en consultas.",
    )
    # SET_NULL: si la carrera sale del catálogo, la consulta se conserva.
    carrera = models.ForeignKey(
        "catalogo.Carrera",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="publicaciones",
        help_text="Opcional, solo para consultas.",
    )
    puntaje = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="De 1 a 5, solo para reseñas.",
    )
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.PENDIENTE
    )
    creada_en = models.DateTimeField(auto_now_add=True)
    moderada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="publicaciones_moderadas",
    )
    moderada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "publicacion_comunidad"
        verbose_name = "publicación"
        verbose_name_plural = "publicaciones"
        ordering = ["-creada_en"]
        indexes = [models.Index(fields=["estado", "tipo"])]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        tipo="resena",
                        instituto__isnull=False,
                        puntaje__gte=1,
                        puntaje__lte=5,
                    )
                    | (models.Q(tipo="consulta") & ~models.Q(categoria=""))
                ),
                name="publicacion_datos_segun_tipo",
            ),
            models.UniqueConstraint(
                fields=["autor", "instituto"],
                condition=models.Q(tipo="resena"),
                name="una_resena_por_instituto",
            ),
        ]

    def __str__(self):
        return self.titulo


class AdjuntoPublicacion(models.Model):
    """Imagen o PDF de una publicación (ver ``comunidad.adjuntos``).

    Está en su propia tabla para no leer el archivo al listar.
    """

    publicacion = models.OneToOneField(
        Publicacion, on_delete=models.CASCADE, related_name="adjunto"
    )
    nombre = models.CharField(max_length=150)
    tipo_contenido = models.CharField(max_length=30)
    contenido = models.BinaryField()
    subido_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "adjunto_publicacion"
        verbose_name = "adjunto"
        verbose_name_plural = "adjuntos"

    def __str__(self):
        return self.nombre

    @property
    def es_imagen(self):
        return self.tipo_contenido.startswith("image/")


class Respuesta(models.Model):
    """Respuesta a una publicación (ver ``services.responder``)."""

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "En moderación"
        PUBLICADA = "publicada", "Publicada"
        RECHAZADA = "rechazada", "Rechazada"

    publicacion = models.ForeignKey(
        Publicacion, on_delete=models.CASCADE, related_name="respuestas"
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="respuestas_comunidad",
    )
    relacion = models.CharField(
        "relación con el tema", max_length=12, choices=Relacion.choices
    )
    texto = models.TextField()
    # Se publica al instante; vuelve a moderación solo si las denuncias
    # llegan al umbral (``services.denunciar_respuesta``).
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.PUBLICADA
    )
    creada_en = models.DateTimeField(auto_now_add=True)

    # El autor la edita o elimina mientras la ve; lo rechazado, no.
    ESTADOS_GESTIONABLES = (Estado.PUBLICADA, Estado.PENDIENTE)

    class Meta:
        db_table = "respuesta_comunidad"
        verbose_name = "respuesta"
        verbose_name_plural = "respuestas"
        ordering = ["creada_en"]

    def __str__(self):
        return f"Respuesta a «{self.publicacion}»"


class Voto(models.Model):
    """Voto "útil" de un usuario a una publicación."""

    publicacion = models.ForeignKey(
        Publicacion, on_delete=models.CASCADE, related_name="votos"
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="votos_comunidad",
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "voto_comunidad"
        verbose_name = "voto"
        verbose_name_plural = "votos"
        constraints = [
            models.UniqueConstraint(
                fields=["publicacion", "usuario"], name="un_voto_por_usuario"
            ),
        ]


class PublicacionGuardada(models.Model):
    """Publicación que una persona guardó para volver a verla (privado)."""

    publicacion = models.ForeignKey(
        Publicacion, on_delete=models.CASCADE, related_name="guardados"
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="publicaciones_guardadas",
    )
    guardada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "publicacion_guardada"
        verbose_name = "publicación guardada"
        verbose_name_plural = "publicaciones guardadas"
        constraints = [
            models.UniqueConstraint(
                fields=["publicacion", "usuario"],
                name="una_guardada_por_usuario",
            ),
        ]


class Denuncia(models.Model):
    """Denuncia de una publicación (Sección 6.2: revisión humana)."""

    publicacion = models.ForeignKey(
        Publicacion, on_delete=models.CASCADE, related_name="denuncias"
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="denuncias_comunidad",
    )
    motivo = models.CharField(max_length=200, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)
    revisada = models.BooleanField(default=False)

    class Meta:
        db_table = "denuncia_comunidad"
        verbose_name = "denuncia"
        verbose_name_plural = "denuncias"
        ordering = ["revisada", "-creada_en"]
        constraints = [
            models.UniqueConstraint(
                fields=["publicacion", "usuario"],
                name="una_denuncia_por_usuario",
            ),
        ]

    def __str__(self):
        return f"Denuncia de «{self.publicacion}»"


class DenunciaRespuesta(models.Model):
    """Denuncia de una respuesta; la revisa el equipo, como ``Denuncia``."""

    respuesta = models.ForeignKey(
        Respuesta, on_delete=models.CASCADE, related_name="denuncias"
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="denuncias_respuestas",
    )
    motivo = models.CharField(max_length=200, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)
    revisada = models.BooleanField(default=False)

    class Meta:
        db_table = "denuncia_respuesta"
        verbose_name = "denuncia de respuesta"
        verbose_name_plural = "denuncias de respuestas"
        ordering = ["revisada", "-creada_en"]
        constraints = [
            models.UniqueConstraint(
                fields=["respuesta", "usuario"],
                name="una_denuncia_por_respuesta",
            ),
        ]

    def __str__(self):
        return f"Denuncia de una respuesta a «{self.respuesta.publicacion}»"


class NotificacionesQuerySet(models.QuerySet):
    def visibles(self):
        """Las de respuestas y publicaciones que siguen a la vista."""
        return self.filter(
            respuesta__estado=Respuesta.Estado.PUBLICADA,
            publicacion__estado=Publicacion.Estado.PUBLICADA,
        )


class NotificacionComunidad(models.Model):
    """Aviso en el sitio y la app: respondieron una publicación propia.

    Se crea al responder (``services.responder``) y nunca para quien
    responde lo suyo. Se ve solo mientras la respuesta y la publicación
    estén a la vista (``selectors.notificaciones``).
    """

    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notificaciones_comunidad",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="+",
        help_text="Quien respondió.",
    )
    publicacion = models.ForeignKey(
        Publicacion, on_delete=models.CASCADE, related_name="notificaciones"
    )
    respuesta = models.ForeignKey(
        Respuesta, on_delete=models.CASCADE, related_name="notificaciones"
    )
    leida = models.BooleanField(default=False)
    creada_en = models.DateTimeField(auto_now_add=True)

    objects = NotificacionesQuerySet.as_manager()

    class Meta:
        db_table = "notificacion_comunidad"
        verbose_name = "notificación de la comunidad"
        verbose_name_plural = "notificaciones de la comunidad"
        ordering = ["-creada_en", "-pk"]
        indexes = [models.Index(fields=["destinatario", "leida"])]
        constraints = [
            models.UniqueConstraint(
                fields=["destinatario", "respuesta"],
                name="una_notificacion_por_respuesta",
            ),
        ]

    def __str__(self):
        return f"Respuesta a «{self.publicacion}» para {self.destinatario}"


def alias(usuario):
    """Nombre público del autor: primer nombre e inicial ("Lucía M.").

    No se muestra el nombre completo ni el correo (protección de datos).
    """
    partes = (usuario.nombre or "").split()
    if not partes:
        return "Usuario/a"
    if len(partes) == 1:
        return partes[0]
    return f"{partes[0]} {partes[1][0].upper()}."


def iniciales(usuario):
    """Iniciales del alias («Lucía M.» → «LM»), para quien no tiene foto."""
    return "".join(parte[0] for parte in alias(usuario).split()).upper()
