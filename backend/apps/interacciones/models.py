"""Favoritos y solicitudes de información (leads).

DER (Sección 14): FAVORITO, LEAD.
Ajuste: ver docs/decisiones/01-extensiones-der.md (B).
Regla: un lead requiere consentimiento expreso y revocable (Sección 6.5).
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class Favorito(models.Model):
    """Carrera guardada por un usuario (RF09)."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favoritos",
    )
    carrera = models.ForeignKey(
        "catalogo.Carrera",
        on_delete=models.CASCADE,
        related_name="favoritos",
    )
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "favorito"
        verbose_name = "favorito"
        verbose_name_plural = "favoritos"
        ordering = ["-fecha"]
        # Decisión B: id propio + unicidad del par del DER.
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "carrera"],
                name="favorito_usuario_carrera_unico",
            ),
        ]

    def __str__(self):
        return f"{self.usuario} ♥ {self.carrera}"


class Lead(models.Model):
    """Solicitud de información enviada a un instituto con convenio."""

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente de envío"
        ENVIADO = "enviado", "Enviado"
        ERROR_ENVIO = "error_envio", "Error de envío"
        REVOCADO = "revocado", "Consentimiento revocado"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="leads",
    )
    carrera = models.ForeignKey(
        "catalogo.Carrera",
        on_delete=models.PROTECT,
        related_name="leads",
    )
    consentimiento_en = models.DateTimeField(
        "consentimiento otorgado el", default=timezone.now
    )
    revocado_en = models.DateTimeField(
        "consentimiento revocado el", null=True, blank=True
    )
    estado = models.CharField(
        max_length=15, choices=Estado.choices, default=Estado.PENDIENTE
    )

    class Meta:
        db_table = "lead"
        verbose_name = "solicitud de información (lead)"
        verbose_name_plural = "solicitudes de información (leads)"
        ordering = ["-consentimiento_en"]

    def __str__(self):
        return f"Lead {self.usuario} → {self.carrera} ({self.estado})"
