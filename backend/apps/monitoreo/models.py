"""Monitoreo automático de cambios en las fuentes de los institutos.

DER (Sección 14): MONITOR_FUENTE, ALERTA_CAMBIO.
Extensión C6: ALERTA_CAMBIO.prioridad y motivo_descarte (CU13).
MVP de RF16: MONITOR_FUENTE guarda el último texto relevante y los fallos
consecutivos; CORRIDA_MONITOREO registra cada recorrida.
El monitoreo solo genera alertas: nunca publica cambios (Sección 5.3).
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class MonitorFuente(models.Model):
    """URL de un instituto que se vigila periódicamente."""

    class Estado(models.TextChoices):
        ACTIVO = "activo", "Activo"
        PAUSADO = "pausado", "Pausado"
        CON_ERROR = "con_error", "Con error"
        EXCLUIDO = "excluido", "Excluido (a pedido de la institución)"

    instituto = models.ForeignKey(
        "catalogo.Instituto",
        on_delete=models.CASCADE,
        related_name="monitores",
    )
    url = models.URLField("URL", max_length=500)
    hash_ultimo = models.CharField(
        "última huella",
        max_length=64,
        blank=True,
        help_text="SHA-256 del contenido relevante en el último chequeo.",
    )
    texto_ultimo = models.TextField(
        "último texto relevante",
        blank=True,
        help_text="Texto limpio del último chequeo; se usa para el diff.",
    )
    ultimo_chequeo = models.DateTimeField(null=True, blank=True)
    ultimo_cambio = models.DateTimeField(
        "último cambio detectado", null=True, blank=True
    )
    fallos_consecutivos = models.PositiveSmallIntegerField(default=0)
    ultimo_error = models.CharField(max_length=500, blank=True)
    estado = models.CharField(
        max_length=15, choices=Estado.choices, default=Estado.ACTIVO
    )

    class Meta:
        db_table = "monitor_fuente"
        verbose_name = "fuente monitoreada"
        verbose_name_plural = "fuentes monitoreadas"
        ordering = ["instituto", "url"]

    def __str__(self):
        return f"{self.instituto} — {self.url}"


class AlertaCambio(models.Model):
    """Cambio o falla detectada en una fuente, pendiente de revisión."""

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        REVISADA = "revisada", "Revisada"
        DESCARTADA = "descartada", "Descartada"
        ERROR_FUENTE = "error_fuente", "Error de fuente"

    class Prioridad(models.TextChoices):
        # Extensión C6: las alertas sobre fechas de inscripción o bajas
        # de carreras son prioritarias (Sección 5.3.4).
        ALTA = "alta", "Alta"
        MEDIA = "media", "Media"
        BAJA = "baja", "Baja"

    monitor = models.ForeignKey(
        MonitorFuente, on_delete=models.CASCADE, related_name="alertas"
    )
    detectada_en = models.DateTimeField(default=timezone.now)
    resumen_diff = models.TextField(
        "resumen de la diferencia", blank=True
    )
    estado = models.CharField(
        max_length=15, choices=Estado.choices, default=Estado.PENDIENTE
    )
    prioridad = models.CharField(
        max_length=5, choices=Prioridad.choices, default=Prioridad.MEDIA
    )
    motivo_descarte = models.TextField(
        blank=True,
        help_text="Obligatorio al descartar la alerta (CU13, flujo 3a).",
    )
    revisada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alertas_revisadas",
    )

    class Meta:
        db_table = "alerta_cambio"
        verbose_name = "alerta de cambio"
        verbose_name_plural = "alertas de cambio"
        ordering = ["-detectada_en"]
        indexes = [
            models.Index(fields=["estado", "prioridad"]),
        ]

    def __str__(self):
        return f"Alerta {self.get_prioridad_display()} — {self.monitor}"


class CorridaMonitoreo(models.Model):
    """Una recorrida del monitoreo (comando o "Chequear ahora")."""

    class Origen(models.TextChoices):
        COMANDO = "comando", "Comando programado"
        PANEL = "panel", "Panel del equipo"

    iniciada_en = models.DateTimeField(default=timezone.now)
    finalizada_en = models.DateTimeField(null=True, blank=True)
    origen = models.CharField(
        max_length=10, choices=Origen.choices, default=Origen.COMANDO
    )
    lanzada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="corridas_monitoreo",
    )
    fuentes_revisadas = models.PositiveIntegerField(default=0)
    cambios = models.PositiveIntegerField(default=0)
    errores = models.PositiveIntegerField(default=0)
    alertas_creadas = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "corrida_monitoreo"
        verbose_name = "corrida de monitoreo"
        verbose_name_plural = "corridas de monitoreo"
        ordering = ["-iniciada_en"]

    def __str__(self):
        return f"Corrida {self.iniciada_en:%d/%m/%Y %H:%M}"
