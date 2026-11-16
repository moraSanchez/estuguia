"""Chequea las fuentes monitoreadas de los institutos y genera alertas de
cambio para revisar en /panel/monitoreo/ (RF16, RF17).

Ejemplos (desde backend/):

    python manage.py monitorear_fuentes --sincronizar --simular
    python manage.py monitorear_fuentes --cue 0200026
    python manage.py monitorear_fuentes
    python manage.py monitorear_fuentes --renderizar   # Playwright

Pensado para correr periódicamente (cron o tarea programada). Una fuente
caída no frena la corrida: se registra el fallo y se sigue con la próxima.
"""
from django.core.management.base import BaseCommand

from apps.catalogo.ingesta.scraping.cliente import ClienteEtico
from apps.catalogo.models import Instituto
from apps.monitoreo import vigilancia
from apps.monitoreo.vigilancia import Resultado


def crear_cliente(demora=None):
    """Punto de extensión para las pruebas (se reemplaza por un falso)."""
    return ClienteEtico(demora=demora)


class Command(BaseCommand):
    help = (
        "Descarga las fuentes activas de los institutos, compara su texto "
        "con la última versión y crea alertas pendientes ante cambios o "
        "caídas repetidas. Nunca modifica el catálogo."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--sincronizar", action="store_true",
            help=(
                "Antes de chequear, crea las fuentes que falten a partir "
                "del sitio_web de cada instituto."
            ),
        )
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
            help="Cantidad máxima de fuentes a chequear.",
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
            help="Muestra qué cambiaría sin guardar fuentes ni alertas.",
        )

    def handle(self, *args, **opciones):
        simular = opciones["simular"]
        institutos = Instituto.objects.all()
        if opciones["ids"]:
            institutos = institutos.filter(pk__in=opciones["ids"])
        if opciones["cues"]:
            institutos = institutos.filter(cue__in=opciones["cues"])

        if opciones["sincronizar"]:
            self._sincronizar(institutos, simular)

        monitores = vigilancia.monitores_vigilados()
        if opciones["ids"] or opciones["cues"]:
            monitores = monitores.filter(instituto__in=institutos)
        if opciones["limite"]:
            monitores = monitores[:opciones["limite"]]
        monitores = list(monitores)
        if not monitores:
            self.stdout.write(self.style.WARNING(
                "No hay fuentes activas para chequear. Usá --sincronizar "
                "para crearlas desde el sitio_web de los institutos."
            ))
            return

        demora = opciones["demora"]
        cliente = crear_cliente(max(demora, 1.0) if demora else None)
        _, totales = vigilancia.recorrer(
            monitores, cliente,
            renderizar=opciones["renderizar"],
            guardar=not simular,
            al_chequear=self._informar,
        )
        resumen = (
            f"\n{totales.fuentes_revisadas} fuente(s) chequeada(s): "
            f"{totales.cambios} con cambios, {totales.errores} con error, "
            f"{totales.alertas_creadas} alerta(s) nueva(s)."
        )
        if simular:
            self.stdout.write(self.style.WARNING(
                resumen + "\nSimulación: no se guardó ningún cambio."
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                resumen + " Revisalas en /panel/monitoreo/"
            ))

    def _sincronizar(self, institutos, simular):
        if simular:
            faltantes = vigilancia.institutos_sin_monitor(institutos)
            for instituto in faltantes:
                self.stdout.write(f"+ {instituto} — {instituto.sitio_web}")
            self.stdout.write(
                f"Se crearían {len(faltantes)} fuente(s) nueva(s)."
            )
            return
        creados = vigilancia.sincronizar_monitores(institutos)
        for monitor in creados:
            self.stdout.write(self.style.SUCCESS(f"+ {monitor}"))
        self.stdout.write(f"{len(creados)} fuente(s) nueva(s).")

    def _informar(self, monitor, chequeo):
        self.stdout.write(f"\n{monitor}")
        if chequeo.tipo == Resultado.ERROR:
            self.stdout.write(self.style.WARNING(f"  ! {chequeo.detalle}"))
        elif chequeo.tipo == Resultado.CAMBIO:
            self.stdout.write(self.style.SUCCESS("  * Cambió:"))
            for linea in chequeo.detalle.splitlines()[:10]:
                self.stdout.write(f"    {linea}")
        else:
            self.stdout.write(f"  = {chequeo.detalle}")
        if chequeo.alerta is not None:
            self.stdout.write(self.style.SUCCESS(
                f"  → alerta {chequeo.alerta.get_estado_display().lower()} "
                f"(prioridad {chequeo.alerta.get_prioridad_display().lower()})"
            ))
