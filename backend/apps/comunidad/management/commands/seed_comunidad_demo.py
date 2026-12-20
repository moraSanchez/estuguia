"""Carga contenido inicial en la comunidad para presentar ESTUGUIA.

Uso (desde ``backend/``):

    python manage.py seed_comunidad_demo
    python manage.py seed_comunidad_demo --password "una-clave-larga"
    python manage.py seed_comunidad_demo --reset    # borra y vuelve a cargar
    python manage.py seed_comunidad_demo --clean    # solo borra lo cargado

Se puede repetir: no duplica nada. No manda correos. ``--clean`` y
``--reset`` borran únicamente lo que cargó este comando (ver
``apps/comunidad/semilla.py``).
"""
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.comunidad import semilla


class Command(BaseCommand):
    help = (
        "Carga personas, consultas y una conversación con la Escuela Da "
        "Vinci para presentar la comunidad."
    )

    def add_arguments(self, parser):
        modo = parser.add_mutually_exclusive_group()
        modo.add_argument(
            "--clean", action="store_true",
            help="Borra lo que cargó este comando y termina.",
        )
        modo.add_argument(
            "--reset", action="store_true",
            help="Borra lo que cargó este comando y lo vuelve a cargar.",
        )
        parser.add_argument(
            "--forzar", action="store_true",
            help="Borra aunque haya respuestas de personas reales.",
        )
        parser.add_argument(
            "--password", default=None,
            help=(
                "Contraseña para entrar como "
                f"{semilla.correo(semilla.PROTAGONISTA)} y mostrar «Mis "
                "consultas». Sin ella, ninguna cuenta puede iniciar sesión."
            ),
        )

    @transaction.atomic
    def handle(self, *args, **opciones):
        if opciones["password"]:
            try:
                validate_password(opciones["password"])
            except ValidationError as error:
                raise CommandError(" ".join(error.messages)) from error
        if opciones["clean"] or opciones["reset"]:
            self._quitar(opciones["forzar"])
        if opciones["clean"]:
            return

        resumen = semilla.cargar(password=opciones["password"])
        self.stdout.write(self.style.SUCCESS(
            f"Se crearon {resumen['personas']} cuenta(s), "
            f"{resumen['publicaciones']} consulta(s) en la comunidad y "
            f"{resumen['conversaciones']} conversación(es) con el instituto."
        ))
        if resumen["aviso"]:
            self.stdout.write(self.style.WARNING(
                f"Sin conversaciones con {semilla.INSTITUTO}: "
                f"{resumen['aviso']}"
            ))

    def _quitar(self, forzar):
        ajenas = semilla.respuestas_ajenas().count()
        if ajenas and not forzar:
            raise CommandError(
                f"Hay {ajenas} respuesta(s) de personas reales en las "
                "consultas cargadas y se borrarían con ellas. Para borrar "
                "igual, agregá --forzar."
            )
        self.stdout.write(f"Se borraron {semilla.quitar()} cuenta(s).")
