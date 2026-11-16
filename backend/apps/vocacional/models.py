"""Test vocacional RIASEC con devolución por IA (RAG).

DER (Sección 14): TEST_PREGUNTA, TEST_RESULTADO, TEST_RESPUESTA.
Extensiones: ver docs/decisiones/01-extensiones-der.md (B, C3, C4, C5).
Regla: el puntaje se calcula con reglas fijas; la IA nunca lo modifica.
"""
from pgvector.django import HnswIndex, VectorField

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

# Extensión C5: dimensión de los embeddings (configurable en Gemini).
EMBEDDING_DIMENSIONES = 768


class DimensionRiasec(models.TextChoices):
    """Dimensiones del modelo RIASEC de Holland (Sección 4)."""

    REALISTA = "R", "Realista"
    INVESTIGADOR = "I", "Investigador"
    ARTISTICO = "A", "Artístico"
    SOCIAL = "S", "Social"
    EMPRENDEDOR = "E", "Emprendedor"
    CONVENCIONAL = "C", "Convencional"


class TestPregunta(models.Model):
    """Pregunta versionada del cuestionario RIASEC."""

    texto = models.TextField()
    dimension = models.CharField(
        "dimensión", max_length=1, choices=DimensionRiasec.choices
    )
    version = models.PositiveSmallIntegerField("versión del test")
    activa = models.BooleanField(default=True)

    class Meta:
        db_table = "test_pregunta"
        verbose_name = "pregunta del test"
        verbose_name_plural = "preguntas del test"
        ordering = ["version", "id"]

    def __str__(self):
        return f"v{self.version} [{self.dimension}] {self.texto[:60]}"


class TestResultado(models.Model):
    """Resultado de un test realizado por un usuario."""

    class Estado(models.TextChoices):
        # Extensión C4 (CU05, flujo 3a): el progreso se guarda 7 días.
        EN_CURSO = "en_curso", "En curso"
        COMPLETO = "completo", "Completo"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resultados_test",
    )
    version_test = models.PositiveSmallIntegerField("versión del test")
    puntajes = models.JSONField(
        default=dict,
        blank=True,
        help_text='Puntaje por dimensión, ej.: {"R": 12, "I": 18, ...}',
    )
    fecha = models.DateTimeField(default=timezone.now)
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.EN_CURSO
    )
    # Extensión C3 (RF21, Sección 6.4).
    respuestas_abiertas = models.JSONField(
        default=list,
        blank=True,
        help_text='[{"pregunta": "...", "respuesta": "..."}]',
    )
    devolucion_ia = models.TextField("devolución de la IA", blank=True)

    class Meta:
        db_table = "test_resultado"
        verbose_name = "resultado del test"
        verbose_name_plural = "resultados del test"
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.usuario} — {self.fecha:%d/%m/%Y} ({self.estado})"


class TestRespuesta(models.Model):
    """Respuesta a una pregunta, en escala de 1 a 5 (CU05)."""

    resultado = models.ForeignKey(
        TestResultado, on_delete=models.CASCADE, related_name="respuestas"
    )
    pregunta = models.ForeignKey(
        TestPregunta, on_delete=models.PROTECT, related_name="respuestas"
    )
    valor = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    class Meta:
        db_table = "test_respuesta"
        verbose_name = "respuesta del test"
        verbose_name_plural = "respuestas del test"
        # Decisión B: id propio + unicidad del par del DER.
        constraints = [
            models.UniqueConstraint(
                fields=["resultado", "pregunta"],
                name="test_respuesta_resultado_pregunta_unica",
            ),
            models.CheckConstraint(
                condition=models.Q(valor__gte=1, valor__lte=5),
                name="test_respuesta_valor_1_a_5",
            ),
        ]

    def __str__(self):
        return f"{self.resultado_id}/{self.pregunta_id} = {self.valor}"


class ConsultaIA(models.Model):
    """Cada devolución pedida a la IA (para los límites diarios).

    Se cuenta por usuario si inició sesión y por sesión del navegador si
    no. No guarda el contenido: solo quién, cuándo y si salió bien.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="consultas_ia",
    )
    sesion = models.CharField(max_length=64, blank=True)
    creada_en = models.DateTimeField(default=timezone.now, db_index=True)
    modelo = models.CharField(max_length=60, blank=True)
    exitosa = models.BooleanField(default=False)

    class Meta:
        db_table = "consulta_ia"
        verbose_name = "consulta a la IA"
        verbose_name_plural = "consultas a la IA"
        ordering = ["-creada_en"]

    def __str__(self):
        estado = "ok" if self.exitosa else "falló"
        return f"{self.creada_en:%d/%m/%Y %H:%M} ({estado})"


class CarreraEmbedding(models.Model):
    """Extensión C5: vector semántico de una carrera para el RAG."""

    carrera = models.OneToOneField(
        "catalogo.Carrera",
        on_delete=models.CASCADE,
        related_name="embedding",
    )
    contenido = models.TextField(help_text="Texto que se vectorizó.")
    embedding = VectorField(dimensions=EMBEDDING_DIMENSIONES)
    modelo = models.CharField(
        "modelo de embeddings",
        max_length=100,
        help_text="Permite recalcular si se cambia de proveedor (RNF14).",
    )
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "carrera_embedding"
        verbose_name = "embedding de carrera"
        verbose_name_plural = "embeddings de carreras"
        indexes = [
            HnswIndex(
                name="carrera_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
        ]

    def __str__(self):
        return f"Embedding de {self.carrera} ({self.modelo})"
