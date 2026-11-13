"""Trazabilidad de datos: origen de cada dato y auditoría de cambios.

DER (Sección 14): FUENTE_DATO, AUDITORIA.
Requerimientos: RF14, RF15, RNF05.
"""
from django.conf import settings
from django.db import models


class FuenteDato(models.Model):
    """Origen de un dato publicado (URL o documento) y cuándo se obtuvo."""

    class Tipo(models.TextChoices):
        # Orden de prioridad de la Sección 5.2 (1 = mayor prioridad).
        INSTITUCION_CONVENIO = (
            "institucion_convenio",
            "Información provista por la institución",
        )
        DATOS_ABIERTOS = "datos_abiertos", "Datos abiertos oficiales"
        SITIO_WEB_OFICIAL = "sitio_web_oficial", "Sitio web oficial"
        OTRO_CANAL_OFICIAL = "otro_canal_oficial", "Otro canal oficial"

    tipo = models.CharField(max_length=30, choices=Tipo.choices)
    url_o_documento = models.CharField(
        "URL o documento",
        max_length=500,
        help_text="URL consultada o nombre del documento recibido.",
    )
    fecha_obtencion = models.DateField("fecha de obtención")

    class Meta:
        db_table = "fuente_dato"
        verbose_name = "fuente de dato"
        verbose_name_plural = "fuentes de datos"
        ordering = ["-fecha_obtencion"]

    def __str__(self):
        return f"{self.get_tipo_display()}: {self.url_o_documento}"


class Auditoria(models.Model):
    """Registro inmutable de cada modificación hecha por el equipo."""

    entidad = models.CharField(
        max_length=100, help_text="Nombre del modelo modificado."
    )
    entidad_id = models.IntegerField()
    campo = models.CharField(max_length=100)
    valor_anterior = models.TextField(blank=True, null=True)
    valor_nuevo = models.TextField(blank=True, null=True)
    fuente = models.ForeignKey(
        FuenteDato,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="auditorias",
    )
    admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="auditorias",
        verbose_name="administradora",
    )
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "auditoria"
        verbose_name = "registro de auditoría"
        verbose_name_plural = "auditoría"
        ordering = ["-fecha"]
        indexes = [
            models.Index(fields=["entidad", "entidad_id"]),
        ]

    def __str__(self):
        return f"{self.entidad}#{self.entidad_id}.{self.campo} ({self.fecha})"
