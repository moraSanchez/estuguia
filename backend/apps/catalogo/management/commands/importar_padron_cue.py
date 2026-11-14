"""Importa institutos y sedes de Nivel Superior No Universitario desde el
Padrón Oficial de Establecimientos Educativos.

Ejemplos (desde backend/):

    python manage.py importar_padron_cue padron.xlsx --simular
    python manage.py importar_padron_cue padron.xlsx
    python manage.py importar_padron_cue padron.xlsx --alcance caba-pba
"""
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.catalogo.ingesta.importador import importar_padron
from apps.catalogo.ingesta.padron import (
    ALCANCE_CABA_GBA,
    ALCANCES,
    PadronInvalido,
    filtrar_superior,
    leer_padron,
)

URL_PADRON = (
    "https://www.argentina.gob.ar/educacion/evaluacion-e-informacion-"
    "educativa/padron-oficial-de-establecimientos-educativos"
)


class Command(BaseCommand):
    help = (
        "Carga Instituto, Sede y Localidad del Nivel Superior No "
        "Universitario de CABA y Buenos Aires desde el padrón oficial "
        "(XLSX o CSV). No duplica ni pisa datos cargados."
    )

    def add_arguments(self, parser):
        parser.add_argument("archivo", help="XLSX o CSV del padrón.")
        parser.add_argument(
            "--alcance", choices=ALCANCES, default=ALCANCE_CABA_GBA,
            help=(
                "caba-gba (por defecto, alcance del MVP): CABA y los 24 "
                "partidos del GBA. caba-pba: CABA y toda la provincia."
            ),
        )
        parser.add_argument(
            "--incluir-cursos", action="store_true",
            help="Incluye establecimientos que solo dictan 'SNU - Cursos'.",
        )
        parser.add_argument(
            "--inferir-web", action="store_true",
            help=(
                "Completa sitio_web con el dominio del correo institucional "
                "(ej. info@instituto.edu.ar -> https://instituto.edu.ar). "
                "Ignora gmail, hotmail, abc.gob.ar, bue.edu.ar, etc. "
                "Revisar en el panel."
            ),
        )
        parser.add_argument(
            "--fuente", default=URL_PADRON,
            help="URL o documento que queda registrado como fuente.",
        )
        parser.add_argument(
            "--fecha", type=date.fromisoformat, default=None,
            help="Fecha de obtención (AAAA-MM-DD). Hoy si se omite.",
        )
        parser.add_argument(
            "--simular", action="store_true",
            help="Hace todo el proceso y deshace los cambios al final.",
        )

    def handle(self, *args, **opciones):
        ruta = Path(opciones["archivo"])
        if not ruta.is_file():
            raise CommandError(f"No existe el archivo: {ruta}")

        try:
            filas = list(filtrar_superior(
                leer_padron(ruta),
                alcance=opciones["alcance"],
                incluir_cursos=opciones["incluir_cursos"],
            ))
        except PadronInvalido as error:
            raise CommandError(str(error)) from error

        cues = {f.cue for f in filas}
        self.stdout.write(
            f"Padrón: {len(filas)} sedes de {len(cues)} institutos de Nivel "
            f"Superior No Universitario ({opciones['alcance']})."
        )
        if not filas:
            self.stdout.write(self.style.WARNING("No hay nada para importar."))
            return

        fecha = opciones["fecha"] or date.today()
        documento = f"{opciones['fuente']} (archivo {ruta.name})"
        resumen = importar_padron(
            filas,
            documento=documento,
            fecha_obtencion=fecha,
            inferir_web=opciones["inferir_web"],
            simular=opciones["simular"],
        )

        for aviso in resumen.avisos:
            self.stdout.write(self.style.WARNING(f"  · {aviso}"))
        self.stdout.write(
            f"Institutos: {resumen.institutos_creados} nuevos, "
            f"{resumen.institutos_completados} completados.\n"
            f"Sedes: {resumen.sedes_creadas} nuevas.\n"
            f"Localidades: {resumen.localidades_creadas} nuevas.\n"
            f"Sin cambios: {resumen.sin_cambios}."
        )
        if opciones["simular"]:
            self.stdout.write(self.style.WARNING(
                "Simulación: no se guardó ningún cambio."
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                "Listo. Revisá los institutos en /admin/catalogo/instituto/."
            ))
