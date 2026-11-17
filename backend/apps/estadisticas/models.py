"""Eventos de uso para los indicadores de popularidad y el panel
institucional.

DER (Sección 14): EVENTO_USO (bigint PK).
Requerimientos: RF13 (indicadores para estudiantes) y RF25 (panel
institucional de solo lectura, CU22). Reglas de la Sección 3.3:
- se cuentan visitas únicas por visitante y día, sin bots;
- todo dato de terceros se muestra agregado y solo si supera el umbral
  mínimo de usuarios (``ESTADISTICAS_UMBRAL_MINIMO``).

Ver docs/decisiones/05-estadisticas-y-popularidad.md.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


def hoy_local():
    return timezone.localdate()


class EventoUso(models.Model):
    """Evento anónimo o de usuario (búsqueda, vista, favorito, lead)."""

    class Tipo(models.TextChoices):
        BUSQUEDA = "busqueda", "Búsqueda"
        VISTA_CARRERA = "vista_carrera", "Vista de ficha de carrera"
        VISTA_INSTITUTO = "vista_instituto", "Vista de ficha de instituto"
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
    # Extensión (decisión 05): vistas de la ficha del instituto y
    # agrupación de los eventos de sus carreras para el panel institucional.
    instituto = models.ForeignKey(
        "catalogo.Instituto",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eventos_uso",
    )
    tipo = models.CharField(max_length=25, choices=Tipo.choices)
    fecha = models.DateTimeField(default=timezone.now)
    # Día local del evento y huella seudónima del visitante: permiten
    # contar una sola vista por visitante y día sin guardar su IP.
    dia = models.DateField(default=hoy_local)
    visitante = models.CharField(
        max_length=64,
        blank=True,
        db_default="",
        help_text=(
            "HMAC del usuario, o de IP + navegador + día para visitantes "
            "sin sesión. No permite recuperar la IP."
        ),
    )

    class Meta:
        db_table = "evento_uso"
        verbose_name = "evento de uso"
        verbose_name_plural = "eventos de uso"
        ordering = ["-fecha"]
        indexes = [
            models.Index(fields=["tipo", "fecha"]),
            models.Index(fields=["carrera", "fecha"]),
            models.Index(fields=["instituto", "dia"]),
            models.Index(fields=["tipo", "dia"]),
        ]
        constraints = [
            # Sección 3.3: una vista (o un favorito) por visitante y día.
            models.UniqueConstraint(
                fields=["tipo", "visitante", "carrera", "dia"],
                condition=Q(
                    tipo__in=("vista_carrera", "favorito"),
                    carrera__isnull=False,
                ) & ~Q(visitante=""),
                name="evento_uso_carrera_unico_por_dia",
            ),
            models.UniqueConstraint(
                fields=["tipo", "visitante", "instituto", "dia"],
                condition=Q(
                    tipo="vista_instituto", instituto__isnull=False
                ) & ~Q(visitante=""),
                name="evento_uso_instituto_unico_por_dia",
            ),
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} — {self.fecha:%d/%m/%Y %H:%M}"


class AccesoInstitucional(models.Model):
    """Cuenta nominal de lector institucional (Sección 3.3, CU22).

    La crea el equipo de ESTUGUIA a pedido del instituto y queda asociada
    a su convenio. Da acceso de solo lectura a /panel/instituto/.
    """

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="acceso_institucional",
    )
    instituto = models.ForeignKey(
        "catalogo.Instituto",
        on_delete=models.CASCADE,
        related_name="accesos_institucionales",
    )
    convenio = models.ForeignKey(
        "catalogo.Convenio",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accesos_institucionales",
    )
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "acceso_institucional"
        verbose_name = "acceso institucional"
        verbose_name_plural = "accesos institucionales"
        ordering = ["instituto", "usuario"]

    def __str__(self):
        return f"{self.usuario} — {self.instituto}"

    def clean(self):
        # Solo lectura: la cuenta no puede tener acceso al panel del equipo
        # ni al admin, y tiene que tener el rol de lector institucional.
        usuario = getattr(self, "usuario", None)
        if usuario is None:
            return
        if usuario.rol != usuario.Rol.LECTOR_INSTITUCIONAL:
            raise ValidationError({
                "usuario": "La cuenta tiene que tener el rol «Lector "
                "institucional».",
            })
        if usuario.is_staff or usuario.is_superuser:
            raise ValidationError({
                "usuario": "Una cuenta institucional no puede tener acceso "
                "al panel del equipo.",
            })
        convenio = self.convenio if self.convenio_id else None
        if convenio and convenio.instituto_id != self.instituto_id:
            raise ValidationError({
                "convenio": "El convenio tiene que ser de este instituto.",
            })
