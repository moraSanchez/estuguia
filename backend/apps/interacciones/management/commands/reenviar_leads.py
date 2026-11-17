"""Reintenta el envío de los leads que quedaron con error (CU08, 5a).

Ejemplo (desde backend/):

    python manage.py reenviar_leads

Pensado para correr periódicamente (cron o tarea programada).
"""
from django.core.management.base import BaseCommand

from apps.interacciones import services


class Command(BaseCommand):
    help = "Reenvía por correo los leads en estado «Error de envío»."

    def handle(self, *args, **opciones):
        enviados, fallidos = services.reenviar_leads_con_error()
        self.stdout.write(
            self.style.SUCCESS(
                f"Leads enviados: {enviados}. Siguen con error: {fallidos}."
            )
        )
