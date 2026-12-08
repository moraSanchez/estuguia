"""Favoritos, solicitudes de información (leads) y su hilo de mensajes.

DER (Sección 14): FAVORITO, LEAD.
Ajuste: ver docs/decisiones/01-extensiones-der.md (B).
Regla: un lead requiere consentimiento expreso y revocable (Sección 6.5).

Hilo de consulta: cada lead tiene un hilo interno entre la persona y el
instituto (``MensajeLead``). El instituto responde desde un enlace con
token (sin registrarse) y todo queda registrado para auditoría.
"""
import uuid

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
        VISTO = "visto_por_instituto", "Visto por el instituto"
        EN_CONVERSACION = "en_conversacion", "En conversación"
        CERRADO = "cerrado", "Cerrado"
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
        max_length=20, choices=Estado.choices, default=Estado.PENDIENTE
    )
    # Enlace de respuesta del instituto (/interacciones/consulta/<token>/).
    token_acceso = models.UUIDField(
        "token de acceso del instituto", default=uuid.uuid4, unique=True,
        editable=False,
    )
    token_vence_en = models.DateTimeField(
        "el enlace del instituto vence el", null=True, blank=True
    )
    visto_en = models.DateTimeField(
        "abierto por el instituto el", null=True, blank=True
    )
    cerrado_en = models.DateTimeField("cerrado el", null=True, blank=True)

    class Meta:
        db_table = "lead"
        verbose_name = "solicitud de información (lead)"
        verbose_name_plural = "solicitudes de información (leads)"
        ordering = ["-consentimiento_en"]

    def __str__(self):
        # Sin datos personales: este texto aparece en el admin (listado,
        # historial de cambios, accesibilidad) y en registros.
        return f"Solicitud #{self.pk} → {self.carrera} ({self.estado})"

    @property
    def token_vigente(self):
        """El enlace del instituto sigue sirviendo (no venció)."""
        return self.token_vence_en is None or (
            self.token_vence_en > timezone.now()
        )


class MensajeLead(models.Model):
    """Mensaje del hilo de una solicitud de información."""

    class Remitente(models.TextChoices):
        ESTUDIANTE = "estudiante", "Estudiante"
        INSTITUTO = "instituto", "Instituto"

    lead = models.ForeignKey(
        Lead, on_delete=models.CASCADE, related_name="mensajes"
    )
    remitente_tipo = models.CharField(
        "remitente", max_length=10, choices=Remitente.choices
    )
    cuerpo = models.TextField("mensaje")
    creado_en = models.DateTimeField("enviado el", auto_now_add=True)
    leido_en = models.DateTimeField("leído el", null=True, blank=True)

    class Meta:
        db_table = "mensaje_lead"
        verbose_name = "mensaje de la consulta"
        verbose_name_plural = "mensajes de la consulta"
        ordering = ["creado_en", "pk"]
        indexes = [
            models.Index(
                fields=["lead", "creado_en"], name="mensaje_lead_hilo_idx"
            ),
        ]

    def __str__(self):
        return f"{self.get_remitente_tipo_display()} · lead #{self.lead_id}"
