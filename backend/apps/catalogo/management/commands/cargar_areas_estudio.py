"""Carga las áreas de estudio iniciales con su código RIASEC.

Es idempotente: se puede correr varias veces. Crea las áreas que faltan y
actualiza el código RIASEC de las que ya existen (se buscan por nombre).
No borra áreas cargadas a mano.

Uso:
    python manage.py cargar_areas_estudio
    python manage.py cargar_areas_estudio --simular
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalogo.models import AreaEstudio

# (nombre, código RIASEC): la primera letra es la dimensión principal.
# R realista · I investigador · A artístico · S social · E emprendedor ·
# C convencional.
AREAS_INICIALES = [
    ("Tecnología e Informática", "IC"),
    ("Salud y Bienestar", "SI"),
    ("Administración y Negocios", "EC"),
    ("Educación y Profesorados", "SA"),
    ("Diseño y Arte", "AE"),
    ("Turismo y Gastronomía", "RA"),
    ("Ciencias Sociales y Jurídicas", "SE"),
    ("Industria y Técnica", "RI"),
]


class Command(BaseCommand):
    help = "Crea o actualiza las áreas de estudio iniciales (RIASEC)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--simular",
            action="store_true",
            help="Muestra qué haría sin guardar nada.",
        )

    def handle(self, *args, simular=False, **opciones):
        creadas = actualizadas = sin_cambios = 0
        with transaction.atomic():
            for nombre, codigo in AREAS_INICIALES:
                area = AreaEstudio.objects.filter(
                    nombre__iexact=nombre
                ).first()
                if area is None:
                    AreaEstudio.objects.create(
                        nombre=nombre, codigo_riasec=codigo
                    )
                    creadas += 1
                    self.stdout.write(f"  + {nombre} ({codigo})")
                elif area.codigo_riasec != codigo:
                    self.stdout.write(
                        f"  ~ {area.nombre}: {area.codigo_riasec} -> {codigo}"
                    )
                    area.codigo_riasec = codigo
                    area.save(update_fields=["codigo_riasec"])
                    actualizadas += 1
                else:
                    sin_cambios += 1
            if simular:
                transaction.set_rollback(True)

        prefijo = "[simulación] " if simular else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefijo}Áreas creadas: {creadas}, actualizadas: "
                f"{actualizadas}, sin cambios: {sin_cambios}."
            )
        )
