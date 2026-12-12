"""Aplica los vencimientos de los planes pagos (correr una vez por día).

Con cancelación programada el convenio pasa al Plan Básico; sin ella
queda «vencida». Ejemplo (cron, 00:10):
    python manage.py vencer_suscripciones
"""
from django.core.management.base import BaseCommand

from apps.suscripciones import services


class Command(BaseCommand):
    help = "Aplica los vencimientos de los planes pagos de los institutos."

    def handle(self, *args, **options):
        cantidad = services.vencer_suscripciones()
        self.stdout.write(f"Suscripciones vencidas procesadas: {cantidad}")
