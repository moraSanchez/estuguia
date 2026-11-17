"""Crea una cuenta institucional de solo lectura para /panel/instituto/.

Ejemplos (desde backend/):

    python manage.py crear_cuenta_instituto
    python manage.py crear_cuenta_instituto --instituto "Escuela Da Vinci"
    python manage.py crear_cuenta_instituto --instituto-id 133 \\
        --email escuela.davinci@estuguia.com.ar --password OtraClave2026
    python manage.py crear_cuenta_instituto --quitar-datos-demo

- Busca el instituto, le asegura un convenio vigente que recibe
  solicitudes de información (piloto, si no tiene) y vincula la cuenta
  con rol «Lector institucional» (sin acceso al panel del equipo).
- Si el instituto no tiene actividad, carga 30 días de datos de ejemplo
  (identificados para poder borrarlos con --quitar-datos-demo).
"""
from django.core.management.base import BaseCommand, CommandError

from apps.catalogo.models import Instituto
from apps.estadisticas import cuentas_institucionales as cuentas
from apps.estadisticas import datos_demo

INSTITUTO_POR_DEFECTO = "Escuela Da Vinci"
PASSWORD_POR_DEFECTO = "DemoInstituto2026"


class Command(BaseCommand):
    help = (
        "Crea o actualiza la cuenta de lector institucional (solo lectura) "
        "de un instituto, con su convenio y datos de ejemplo para la demo."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--instituto", default=INSTITUTO_POR_DEFECTO,
            help=(
                "Nombre del instituto (por defecto "
                f"\"{INSTITUTO_POR_DEFECTO}\")."
            ),
        )
        parser.add_argument(
            "--instituto-id", type=int, default=None,
            help="ID del instituto (si el nombre coincide con varios).",
        )
        parser.add_argument(
            "--email", default=None,
            help=(
                "Correo de la cuenta. Por defecto se arma con el nombre: "
                "escuela.davinci@estuguia.com.ar."
            ),
        )
        parser.add_argument(
            "--password", default=PASSWORD_POR_DEFECTO,
            help="Contraseña de la cuenta (por defecto, la de la demo).",
        )
        parser.add_argument(
            "--sin-datos-demo", action="store_true",
            help="No cargar datos de ejemplo.",
        )
        parser.add_argument(
            "--quitar-datos-demo", action="store_true",
            help="Borra los datos de ejemplo del instituto y termina.",
        )

    def handle(self, *args, **opciones):
        instituto = self._instituto(opciones)
        if opciones["quitar_datos_demo"]:
            borrados = datos_demo.quitar_datos_demo(instituto)
            self.stdout.write(self.style.SUCCESS(
                f"Se borraron {borrados} evento(s) de ejemplo de {instituto}."
            ))
            return

        email = opciones["email"] or cuentas.correo_para(
            opciones["instituto"] if opciones["instituto_id"] is None
            else instituto.nombre
        )
        try:
            resultado = cuentas.crear_cuenta_institucional(
                instituto, email, opciones["password"]
            )
        except cuentas.ErrorCuenta as error:
            raise CommandError(str(error)) from error

        accion = "creada" if resultado.usuario_creado else "actualizada"
        self.stdout.write(
            self.style.SUCCESS(f"Cuenta institucional {accion}.")
        )
        if resultado.convenio_creado:
            self.stdout.write(
                "Se creó un convenio piloto vigente: los estudiantes ya "
                "pueden pedirle información desde las fichas publicadas."
            )
        self._datos_demo(instituto, opciones)
        self.stdout.write("")
        self.stdout.write(f"  Correo:      {resultado.usuario.email}")
        self.stdout.write(f"  Contraseña:  {opciones['password']}")
        self.stdout.write(
            f"  Instituto:   {instituto.nombre} (id {instituto.pk})"
        )
        self.stdout.write("  Panel:       /panel/instituto/")

    def _instituto(self, opciones):
        if opciones["instituto_id"] is not None:
            instituto = Instituto.objects.filter(
                pk=opciones["instituto_id"]
            ).first()
            if instituto is None:
                raise CommandError(
                    f"No existe el instituto {opciones['instituto_id']}."
                )
            return instituto
        try:
            return cuentas.buscar_instituto(opciones["instituto"])
        except cuentas.ErrorCuenta as error:
            raise CommandError(str(error)) from error

    def _datos_demo(self, instituto, opciones):
        if opciones["sin_datos_demo"]:
            return
        if datos_demo.tiene_actividad_real(instituto):
            self.stdout.write(
                "El instituto ya tiene actividad real: no se cargan datos "
                "de ejemplo."
            )
            return
        if datos_demo.tiene_datos_demo(instituto):
            self.stdout.write("Los datos de ejemplo ya estaban cargados.")
            return
        resumen = datos_demo.cargar_datos_demo(instituto)
        self.stdout.write(
            f"Datos de ejemplo: {resumen['eventos']} eventos en 30 días, "
            f"{resumen['favoritos']} favoritos y {resumen['solicitudes']} "
            f"solicitudes de {resumen['estudiantes']} estudiantes ficticios "
            f"({resumen['carreras']} carrera(s)). Se borran con "
            "--quitar-datos-demo."
        )
