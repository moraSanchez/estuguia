"""Agrega el mismo período de inscripción a varias carreras publicadas.

Ejemplo (desde backend/):

    python manage.py cargar_periodos_inscripcion \
        --carreras 342 341 154 --ciclo 2027 \
        --inicio 2027-02-15 --fin 2027-03-15 \
        --tipo-fuente sitio_web_oficial \
        --fuente https://instituto.example/inscripcion \
        --admin correo@de-la-administradora --simular

Sin ``--simular`` guarda los cambios. Se puede repetir: si la carrera ya
tiene un período de ese ciclo, no lo toca. La fuente es la página o el
documento donde figuran esas fechas, y la ficha muestra su tipo: cada
instituto se carga por separado, con la suya. Todo queda auditado a nombre
de la administradora indicada.
"""
from datetime import date

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogo import services
from apps.catalogo.models import Carrera
from apps.cuentas.models import Usuario
from apps.trazabilidad.models import FuenteDato


class Command(BaseCommand):
    help = (
        "Agrega un período de inscripción a las carreras indicadas, con "
        "fuente y auditoría. No modifica los que ya existen."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--carreras", required=True, nargs="+", type=int, metavar="ID",
            help="IDs de las carreras publicadas.",
        )
        parser.add_argument(
            "--ciclo", required=True, type=int, help="Ciclo lectivo: 2027.",
        )
        parser.add_argument(
            "--inicio", required=True, type=date.fromisoformat,
            metavar="AAAA-MM-DD", help="Apertura de la inscripción.",
        )
        parser.add_argument(
            "--fin", required=True, type=date.fromisoformat,
            metavar="AAAA-MM-DD", help="Cierre de la inscripción.",
        )
        parser.add_argument(
            "--fuente", required=True,
            help="URL o documento donde figuran esas fechas.",
        )
        parser.add_argument(
            "--tipo-fuente", required=True, choices=FuenteDato.Tipo.values,
            help="Tipo de fuente; se muestra en la ficha de la carrera.",
        )
        parser.add_argument(
            "--admin", required=True,
            help="Correo de la administradora que firma la auditoría.",
        )
        parser.add_argument(
            "--simular", action="store_true",
            help="Muestra qué haría, sin guardar nada.",
        )

    def handle(self, *args, **opciones):
        administradora = Usuario.objects.filter(
            email__iexact=opciones["admin"],
            rol=Usuario.Rol.ADMINISTRADORA, is_active=True,
        ).first()
        if administradora is None:
            raise CommandError(
                f"No hay una administradora activa {opciones['admin']}."
            )
        try:
            with transaction.atomic():
                resultado = services.cargar_periodos(
                    opciones["carreras"], ciclo=opciones["ciclo"],
                    inicio=opciones["inicio"], fin=opciones["fin"],
                    tipo_fuente=opciones["tipo_fuente"],
                    documento=opciones["fuente"].strip(),
                    admin=administradora,
                )
                transaction.set_rollback(opciones["simular"])
        except Carrera.DoesNotExist as error:
            raise CommandError(str(error)) from error
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error

        for titulo, carreras in [
            ("Cargadas", resultado.cargadas),
            ("Ya tenían estas fechas", resultado.sin_cambios),
            ("Con otras fechas para el ciclo (no se tocaron)",
             resultado.con_otras_fechas),
            ("No publicadas (no se tocaron)", resultado.no_publicadas),
        ]:
            if carreras:
                self.stdout.write(f"{titulo}: {len(carreras)}")
            for carrera in carreras:
                self.stdout.write(
                    f"  {carrera.pk} · {carrera.instituto.nombre} · "
                    f"{carrera.nombre}"
                )
        if opciones["simular"]:
            self.stdout.write(self.style.WARNING(
                "Simulación: no se guardó ningún cambio."
            ))
