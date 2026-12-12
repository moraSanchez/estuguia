"""Pagos de la suscripción institucional con Mercado Pago (Checkout Pro).

El plan vigente y su vencimiento viven en ``catalogo.Convenio``; acá
queda cada intento de pago, con las referencias de Mercado Pago y los
metadatos mínimos para auditarlo (sin datos personales del pagador).
"""
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.catalogo.models import Convenio


def nueva_referencia():
    return uuid.uuid4().hex


class PagoSuscripcion(models.Model):
    """Intento de pago de un plan, de la preferencia a la acreditación."""

    class Estado(models.TextChoices):
        PENDING = "pending", "Pendiente"
        APPROVED = "approved", "Aprobado"
        REJECTED = "rejected", "Rechazado"
        CANCELLED = "cancelled", "Cancelado"

    convenio = models.ForeignKey(
        Convenio, on_delete=models.PROTECT, related_name="pagos"
    )
    plan = models.CharField(max_length=15, choices=Convenio.Plan.choices)
    monto = models.DecimalField(max_digits=12, decimal_places=2)
    moneda = models.CharField(max_length=3, default="ARS")
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.PENDING
    )
    # Estado y detalle tal como los informa Mercado Pago (in_process,
    # cc_rejected_insufficient_amount, refunded, ...).
    estado_mp = models.CharField(
        "estado en Mercado Pago", max_length=30, blank=True
    )
    detalle_mp = models.CharField(
        "detalle en Mercado Pago", max_length=80, blank=True
    )
    external_reference = models.CharField(
        max_length=64, unique=True, default=nueva_referencia, editable=False
    )
    preference_id = models.CharField(max_length=80, blank=True)
    payment_id = models.CharField(max_length=40, blank=True, db_index=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pagos_suscripcion",
        help_text="Cuenta del instituto que inició el pago.",
    )
    creado_en = models.DateTimeField(default=timezone.now)
    actualizado_en = models.DateTimeField(auto_now=True)
    aprobado_en = models.DateTimeField(null=True, blank=True)
    # Período que habilitó el pago, una vez aprobado.
    periodo_desde = models.DateField(null=True, blank=True)
    periodo_hasta = models.DateField(null=True, blank=True)
    metadatos = models.JSONField(
        default=dict, blank=True,
        help_text="Datos mínimos del pago y eventos recibidos (auditoría).",
    )

    class Meta:
        db_table = "pago_suscripcion"
        verbose_name = "pago de suscripción"
        verbose_name_plural = "pagos de suscripción"
        ordering = ["-creado_en", "-pk"]

    def __str__(self):
        return (
            f"{self.convenio.instituto} — Plan {self.get_plan_display()} "
            f"({self.get_estado_display()})"
        )
