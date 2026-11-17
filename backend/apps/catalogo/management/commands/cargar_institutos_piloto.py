"""Carga y publica los institutos piloto relevados a mano (H3).

Ejemplos (desde backend/):

    python manage.py cargar_institutos_piloto \
        --admin agustina.miranda@davinci.edu.ar --simular
    python manage.py cargar_institutos_piloto \
        --admin agustina.miranda@davinci.edu.ar
    python manage.py cargar_institutos_piloto --admin ... --solo iag

Los datos están en ``apps/catalogo/ingesta/datos_piloto.py``. Todo queda
auditado a nombre de la administradora indicada.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogo.ingesta.carga_verificada import cargar_instituto
from apps.catalogo.ingesta.datos_piloto import INSTITUTOS_PILOTO
from apps.cuentas.models import Usuario


class Simulacion(Exception):
    """Revierte la transacción de una corrida con --simular."""


class Command(BaseCommand):
    help = (
        "Actualiza los institutos piloto, carga sus carreras con fuente y "
        "auditoría, crea el convenio piloto y publica."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--admin", required=True,
            help="Correo de la administradora que firma la auditoría.",
        )
        parser.add_argument(
            "--solo", choices=sorted(INSTITUTOS_PILOTO),
            help="Cargar un solo instituto.",
        )
        parser.add_argument(
            "--simular", action="store_true",
            help="Muestra qué haría y deshace todo al final.",
        )

    def handle(self, *args, admin, solo, simular, **opciones):
        administradora = Usuario.objects.filter(
            email__iexact=admin, rol=Usuario.Rol.ADMINISTRADORA,
            is_active=True,
        ).first()
        if administradora is None:
            raise CommandError(f"No hay una administradora activa {admin}.")
        claves = [solo] if solo else list(INSTITUTOS_PILOTO)
        try:
            with transaction.atomic():
                for clave in claves:
                    self._informar(cargar_instituto(
                        INSTITUTOS_PILOTO[clave], admin=administradora
                    ))
                if simular:
                    raise Simulacion
        except Simulacion:
            self.stdout.write(self.style.WARNING(
                "Simulación: no se guardó ningún cambio."
            ))

    def _informar(self, resumen):
        if resumen.incompletas:
            for carrera, faltan in resumen.incompletas:
                self.stderr.write(
                    f"  {carrera.nombre}: faltan {', '.join(faltan)}"
                )
            raise CommandError(
                f"{resumen.instituto}: hay carreras incompletas, no se "
                "cargó nada."
            )
        self.stdout.write(self.style.SUCCESS(resumen.instituto))
        for nombre in resumen.publicadas:
            self.stdout.write(f"  publicada: {nombre}")
        if resumen.dadas_de_baja:
            self.stdout.write(
                f"  dadas de baja (duplicadas): {resumen.dadas_de_baja}"
            )
        self.stdout.write(
            "  convenio piloto: "
            + ("creado" if resumen.convenio_creado else "ya existía")
        )
