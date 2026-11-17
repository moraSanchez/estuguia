"""Alta de cuentas institucionales de solo lectura (Sección 3.3, CU22).

Las cuentas son nominales, con correo bajo el dominio de la plataforma
(``escuela.davinci@estuguia.com.ar``), rol «Lector institucional», sin
acceso al panel del equipo, y quedan asociadas a un convenio vigente.
"""
import re
from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.catalogo.models import Convenio, Instituto
from apps.cuentas.models import Usuario

from .models import AccesoInstitucional

DOMINIO = "estuguia.com.ar"

# Abreviaturas frecuentes en los nombres del padrón.
ABREVIATURAS = {
    "esc": "escuela", "sup": "superior", "inst": "instituto",
    "prof": "profesorado", "tec": "tecnico", "form": "formacion",
}
PALABRAS_VACIAS = {"de", "del", "la", "las", "los", "el", "y", "en", "da"}


class ErrorCuenta(Exception):
    """No se puede crear la cuenta (instituto ambiguo, correo en uso...)."""


@dataclass
class ResultadoCuenta:
    usuario: Usuario
    instituto: Instituto
    convenio: Convenio
    usuario_creado: bool
    convenio_creado: bool


def _palabras(texto):
    palabras = []
    for palabra in slugify(texto).split("-"):
        palabra = ABREVIATURAS.get(palabra, palabra)
        if len(palabra) > 1 and palabra not in PALABRAS_VACIAS:
            palabras.append(palabra)
    return palabras


def buscar_instituto(texto):
    """Busca un instituto por nombre: exacto, luego por palabras.

    "Escuela Da Vinci" encuentra "Leonardo Da Vinci Esc. Sup. de Arte
    Multimedial" (todas las palabras de la búsqueda están en el nombre,
    contando las abreviaturas). Lanza ``ErrorCuenta`` si no hay
    coincidencias o si hay más de una.
    """
    exacto = list(Instituto.objects.filter(nombre__iexact=texto.strip()))
    if len(exacto) == 1:
        return exacto[0]
    buscadas = set(_palabras(texto))
    if not buscadas:
        raise ErrorCuenta("Indicá el nombre del instituto.")
    # Se compara en Python: en la base el nombre puede estar abreviado
    # ("Esc. Sup."), así que un icontains no alcanza.
    coincidencias = [
        instituto for instituto in Instituto.objects.only("pk", "nombre")
        if buscadas <= set(_palabras(instituto.nombre))
    ]
    if not coincidencias:
        raise ErrorCuenta(f"No encontré ningún instituto «{texto}».")
    if len(coincidencias) > 1:
        opciones = "; ".join(f"{i.pk}: {i.nombre}" for i in coincidencias)
        raise ErrorCuenta(
            f"Hay varios institutos para «{texto}» ({opciones}). "
            "Usá --instituto-id."
        )
    return coincidencias[0]


def correo_para(nombre):
    """"Escuela Da Vinci" → "escuela.davinci@estuguia.com.ar"."""
    partes = [p for p in slugify(nombre).split("-") if p]
    if not partes:
        raise ErrorCuenta("No se puede armar un correo con ese nombre.")
    local = partes[0]
    if len(partes) > 1:
        local += "." + "".join(partes[1:])
    local = re.sub(r"[^a-z0-9.]", "", local)[:64]
    return f"{local}@{DOMINIO}"


def _convenio_vigente(instituto, email_contacto):
    convenio = (
        Convenio.objects.filter(
            instituto=instituto,
            estado=Convenio.Estado.VIGENTE,
            tipo__in=Convenio.TIPOS_CON_LEADS,
        ).order_by("-fecha_inicio").first()
    )
    if convenio is not None:
        return convenio, False
    convenio = Convenio.objects.create(
        instituto=instituto,
        tipo=Convenio.Tipo.PILOTO,
        email_contacto=email_contacto,
        fecha_inicio=timezone.localdate(),
        estado=Convenio.Estado.VIGENTE,
    )
    return convenio, True


@transaction.atomic
def crear_cuenta_institucional(instituto, email, password):
    """Crea (o reactiva) la cuenta de lector, el convenio y el acceso.

    Si la cuenta ya existe y es de lector, se le actualiza la contraseña.
    """
    email = Usuario.objects.normalize_email(email).lower()
    usuario = Usuario.objects.filter(email__iexact=email).first()
    creado = usuario is None
    if creado:
        usuario = Usuario.objects.create_user(
            email=email,
            password=password,
            nombre=instituto.nombre[:150],
            rol=Usuario.Rol.LECTOR_INSTITUCIONAL,
            declara_mayor_18=True,
            acepta_terminos_en=timezone.now(),
        )
    else:
        if usuario.rol != Usuario.Rol.LECTOR_INSTITUCIONAL or (
            usuario.is_staff or usuario.is_superuser
        ):
            raise ErrorCuenta(
                f"{email} ya existe y no es una cuenta institucional."
            )
        otro = AccesoInstitucional.objects.filter(usuario=usuario).exclude(
            instituto=instituto
        ).first()
        if otro is not None:
            raise ErrorCuenta(
                f"{email} ya está vinculada a {otro.instituto}."
            )
        usuario.set_password(password)
        usuario.is_active = True
        usuario.save(update_fields=["password", "is_active"])

    convenio, convenio_creado = _convenio_vigente(instituto, email)
    if not instituto.convenio_activo:
        instituto.convenio_activo = True
        instituto.save(update_fields=["convenio_activo"])
    acceso, _ = AccesoInstitucional.objects.get_or_create(
        usuario=usuario,
        defaults={"instituto": instituto, "convenio": convenio},
    )
    acceso.instituto = instituto
    acceso.convenio = convenio
    acceso.activo = True
    acceso.full_clean()
    acceso.save()
    return ResultadoCuenta(
        usuario=usuario, instituto=instituto, convenio=convenio,
        usuario_creado=creado, convenio_creado=convenio_creado,
    )
