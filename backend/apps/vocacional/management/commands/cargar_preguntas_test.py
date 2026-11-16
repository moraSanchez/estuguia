"""Carga el banco de preguntas RIASEC (apps/vocacional/banco_preguntas.py).

Idempotente: crea solo las preguntas que faltan en la versión y deja
activas las del banco. No borra preguntas (pueden tener respuestas).

Uso:
    python manage.py cargar_preguntas_test
    python manage.py cargar_preguntas_test --simular
"""
from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.vocacional.banco_preguntas import PREGUNTAS, VERSION_ACTUAL
from apps.vocacional.models import DimensionRiasec, TestPregunta


class Command(BaseCommand):
    help = "Crea las preguntas del test RIASEC que falten (idempotente)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--simular", action="store_true",
            help="Muestra qué haría sin guardar nada.",
        )

    def handle(self, *args, simular=False, **opciones):
        por_dimension = Counter(dim for dim, _ in PREGUNTAS)
        if set(por_dimension) != set(DimensionRiasec.values):
            raise CommandError("El banco no cubre las 6 dimensiones RIASEC.")

        creadas = existentes = 0
        with transaction.atomic():
            for dimension, texto in PREGUNTAS:
                pregunta, creada = TestPregunta.objects.get_or_create(
                    version=VERSION_ACTUAL, texto=texto,
                    defaults={"dimension": dimension, "activa": True},
                )
                if creada:
                    creadas += 1
                    self.stdout.write(f"  + [{dimension}] {texto}")
                else:
                    existentes += 1
                    if pregunta.dimension != dimension or not pregunta.activa:
                        pregunta.dimension = dimension
                        pregunta.activa = True
                        pregunta.save(update_fields=["dimension", "activa"])
            if simular:
                transaction.set_rollback(True)

        prefijo = "[simulación] " if simular else ""
        detalle = ", ".join(
            f"{d}: {n}" for d, n in sorted(por_dimension.items())
        )
        self.stdout.write(self.style.SUCCESS(
            f"{prefijo}Versión {VERSION_ACTUAL}: {creadas} creadas, "
            f"{existentes} ya existían ({detalle})."
        ))
