"""Eventos de uso para los indicadores de popularidad.

DER (Sección 14): EVENTO_USO (bigint PK).
Requerimientos: RF13. Los indicadores se muestran solo si superan el
umbral mínimo de usuarios (Sección 3.3).
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class EventoUso(models.Model):
    """Evento anónimo o de usuario (búsqueda, vista, favorito, lead)."""

    class Tipo(models.TextChoices):
        BUSQUEDA = "busqueda", "Búsqueda"
        VISTA_CARRERA = "vista_carrera", "Vista de ficha de carrera"
        FAVORITO = "favorito", "Favorito"
        SOLICITUD_INFORMACION = (
            "solicitud_informacion",
            "Solicitud de información",
        )

    id = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eventos_uso",
    )
    carrera = models.ForeignKey(
        "catalogo.Carrera",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eventos_uso",
    )
    tipo = models.CharField(max_length=25, choices=Tipo.choices)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "evento_uso"
        verbose_name = "evento de uso"
        verbose_name_plural = "eventos de uso"
        ordering = ["-fecha"]
        indexes = [
            models.Index(fields=["tipo", "fecha"]),
            models.Index(fields=["carrera", "fecha"]),
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} — {self.fecha:%d/%m/%Y %H:%M}"
