"""Detecta carreras en los sitios web de los institutos cargados y las
guarda como borradores para revisar en /admin/.

Ejemplos (desde backend/):

    python manage.py raspar_carreras_institutos --simular --limite 5
    python manage.py raspar_carreras_institutos --cue 0200026
    python manage.py raspar_carreras_institutos
    python manage.py raspar_carreras_institutos --renderizar   # Playwright
"""
from datetime import date

from django.core.management.base import BaseCommand

from apps.catalogo.ingesta.scraping.cliente import ClienteEtico
from apps.catalogo.ingesta.scraping.extractores import extractor_para
from apps.catalogo.ingesta.scraping.guardado import guardar_carreras
from apps.catalogo.models import Instituto


def crear_cliente(demora=None):
    """Punto de extensión para las pruebas (se reemplaza por un falso)."""
    return ClienteEtico(demora=demora)


class Command(BaseCommand):
    help = (
        "Recorre el sitio_web de cada instituto, detecta su oferta de "
        "carreras y crea las nuevas como borrador con su fuente. Respeta "
        "robots.txt y limita la frecuencia de consulta."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--instituto", type=int, action="append", dest="ids",
            help="ID del instituto (se puede repetir).",
        )
        parser.add_argument(
            "--cue", action="append", dest="cues",
            help="CUE del instituto (se puede repetir).",
        )
        parser.add_argument(
            "--limite", type=int, default=None,
            help="Cantidad máxima de institutos a recorrer.",
        )
        parser.add_argument(
            "--max-paginas", type=int, default=8,
            help="Páginas por sitio como máximo (por defecto 8).",
        )
        parser.add_argument(
            "--demora", type=float, default=None,
            help="Segundos entre pedidos al mismo sitio (mínimo 1).",
        )
        parser.add_argument(
            "--renderizar", action="store_true",
            help=(
                "Usa Playwright para sitios que cargan el contenido con "
                "JavaScript (requiere 'playwright install chromium')."
            ),
        )
        parser.add_argument(
            "--simular", action="store_true",
            help="Muestra lo que detecta sin guardar nada.",
        )

    def handle(self, *args, **opciones):
        institutos = Instituto.objects.exclude(sitio_web="").order_by("pk")
        if opciones["ids"]:
            institutos = institutos.filter(pk__in=opciones["ids"])
        if opciones["cues"]:
            institutos = institutos.filter(cue__in=opciones["cues"])
        if opciones["limite"]:
            institutos = institutos[:opciones["limite"]]
        institutos = list(institutos)
        if not institutos:
            self.stdout.write(self.style.WARNING(
                "No hay institutos con sitio web para recorrer. Cargá el "
                "sitio_web en el panel o importá el padrón con --inferir-web."
            ))
            return

        demora = opciones["demora"]
        cliente = crear_cliente(max(demora, 1.0) if demora else None)
        hoy = date.today()
        total_creadas = 0
        for instituto in institutos:
            self.stdout.write(f"\n{instituto} — {instituto.sitio_web}")
            extractor = extractor_para(instituto.sitio_web)
            resultado = extractor.extraer(
                cliente, instituto.sitio_web,
                max_paginas=opciones["max_paginas"],
                renderizar=opciones["renderizar"],
            )
            for error in resultado.errores:
                self.stdout.write(self.style.WARNING(f"  ! {error}"))
            self.stdout.write(
                f"  {len(resultado.paginas_visitadas)} página(s), "
                f"{len(resultado.carreras)} carrera(s) detectada(s)."
            )
            if opciones["simular"]:
                for carrera in resultado.carreras:
                    extras = [
                        f"título: {carrera.titulo}" if carrera.titulo else "",
                        f"{carrera.duracion_anios} años"
                        if carrera.duracion_anios else "",
                    ]
                    detalle = "; ".join(e for e in extras if e)
                    self.stdout.write(
                        f"  · {carrera.nombre}"
                        + (f" [{detalle}]" if detalle else "")
                        + f"  <{carrera.url}>"
                    )
                continue
            resumen = guardar_carreras(
                instituto, resultado.carreras, fecha=hoy
            )
            for carrera in resumen.creadas:
                self.stdout.write(self.style.SUCCESS(
                    f"  + {carrera.nombre} (borrador)"
                ))
            if resumen.existentes:
                self.stdout.write(
                    f"  = {len(resumen.existentes)} ya estaban cargadas."
                )
            total_creadas += len(resumen.creadas)

        if opciones["simular"]:
            self.stdout.write(self.style.WARNING(
                "\nSimulación: no se guardó ningún cambio."
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"\n{total_creadas} carrera(s) nueva(s) en borrador. "
                "Revisalas en /admin/catalogo/carrera/?estado__exact=borrador"
            ))
