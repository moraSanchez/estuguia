"""Lee catálogos oficiales centralizados de educación superior y los
concilia con los institutos cargados.

Ejemplos (desde backend/):

    python manage.py raspar_catalogos --listar
    python manage.py raspar_catalogos --catalogo caba-profesorados --simular
"""
from collections import defaultdict
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.catalogo.ingesta.normalizacion import clave
from apps.catalogo.ingesta.scraping.catalogos import CATALOGOS
from apps.catalogo.ingesta.scraping.cliente import ClienteEtico, ErrorDeAcceso
from apps.catalogo.ingesta.scraping.guardado import (
    buscar_instituto,
    guardar_carreras,
)
from apps.catalogo.ingesta.scraping.modelos import CarreraDetectada
from apps.catalogo.models import Instituto


def crear_cliente():
    """Punto de extensión para las pruebas (se reemplaza por un falso)."""
    return ClienteEtico()


class Command(BaseCommand):
    help = (
        "Lee un catálogo oficial de educación superior, informa qué "
        "institutos del catálogo están o faltan en la base y guarda como "
        "borrador las carreras que el catálogo nombre explícitamente."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--catalogo", choices=sorted(CATALOGOS), action="append",
            dest="catalogos", help="Catálogo a leer (se puede repetir).",
        )
        parser.add_argument(
            "--listar", action="store_true",
            help="Lista los catálogos disponibles y termina.",
        )
        parser.add_argument(
            "--simular", action="store_true",
            help="Informa sin guardar nada.",
        )

    def handle(self, *args, **opciones):
        if opciones["listar"] or not opciones["catalogos"]:
            for catalogo in CATALOGOS.values():
                self.stdout.write(f"{catalogo.codigo}: {catalogo.descripcion}")
                self.stdout.write(f"    {catalogo.url}")
            return

        cliente = crear_cliente()
        candidatos = [(clave(i.nombre), i) for i in Instituto.objects.all()]
        for codigo in opciones["catalogos"]:
            catalogo = CATALOGOS[codigo]
            self.stdout.write(f"\n== {catalogo.codigo}")
            try:
                entradas = catalogo.extraer(cliente)
            except ErrorDeAcceso as error:
                raise CommandError(f"{codigo}: {error}") from error
            self._conciliar(entradas, candidatos, opciones["simular"])

    def _conciliar(self, entradas, candidatos, simular):
        encontrados, faltantes = 0, []
        carreras_por_instituto = defaultdict(list)
        for entrada in entradas:
            instituto = buscar_instituto(
                entrada.instituto, cue=entrada.cue, candidatos=candidatos
            )
            if instituto is None:
                faltantes.append(entrada)
                continue
            encontrados += 1
            if entrada.carrera:
                carreras_por_instituto[instituto].append(CarreraDetectada(
                    nombre=entrada.carrera, url=entrada.url_fuente,
                ))

        self.stdout.write(
            f"{len(entradas)} entrada(s): {encontrados} con instituto en la "
            f"base, {len(faltantes)} sin instituto."
        )
        for entrada in faltantes:
            categoria = f" [{entrada.categoria}]" if entrada.categoria else ""
            self.stdout.write(self.style.WARNING(
                f"  ? {entrada.instituto}{categoria}"
            ))
        if not carreras_por_instituto:
            self.stdout.write(
                "El catálogo no nombra carreras concretas: no se crea "
                "ninguna (solo se informa la conciliación de institutos)."
            )
            return
        if simular:
            for instituto, carreras in carreras_por_instituto.items():
                for carrera in carreras:
                    self.stdout.write(f"  · {instituto}: {carrera.nombre}")
            self.stdout.write(self.style.WARNING(
                "Simulación: no se guardó ningún cambio."
            ))
            return
        hoy = date.today()
        for instituto, carreras in carreras_por_instituto.items():
            resumen = guardar_carreras(instituto, carreras, fecha=hoy)
            for carrera in resumen.creadas:
                self.stdout.write(self.style.SUCCESS(
                    f"  + {instituto}: {carrera.nombre} (borrador)"
                ))
