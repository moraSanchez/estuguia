"""Activa Row Level Security en todas las tablas del esquema public.

Ver ``apps.cuentas.seguridad_bd``. También corre solo después de migrate.

Uso:
    python manage.py activar_rls
"""
from django.core.management.base import BaseCommand

from apps.cuentas.seguridad_bd import activar_rls


class Command(BaseCommand):
    help = "Activa RLS (sin políticas) en las tablas de public de Supabase."

    def add_arguments(self, parser):
        parser.add_argument("--database", default="default")

    def handle(self, *args, database="default", **opciones):
        tablas = activar_rls(using=database)
        for tabla in tablas:
            self.stdout.write(f"  RLS activado: {tabla}")
        self.stdout.write(
            self.style.SUCCESS(
                f"Listo: {len(tablas)} tabla(s) nuevas con RLS."
                if tablas else "Todas las tablas de public ya tenían RLS."
            )
        )
