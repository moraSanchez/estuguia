"""Reglas de negocio de las cuentas de usuario.

Las usan la API (``apps.api``) y, más adelante, el sitio web
(``apps.web``), para que ambos registren e identifiquen usuarios igual.

Reglas (RF01, RF02, Sección 6.5):
- Para crear una cuenta hay que declarar ser mayor de 18 años y aceptar
  los Términos y Condiciones; la fecha de aceptación queda guardada.
- Una cuenta de Google se vincula por ``google_sub``; si ya existe una
  cuenta con el mismo correo (verificado por Google), se vinculan.
"""
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .models import Usuario


class ErrorCuenta(Exception):
    """Error de negocio con un código estable para los clientes."""

    codigo = "error_cuenta"

    def __init__(self, mensaje):
        super().__init__(mensaje)
        self.mensaje = mensaje


class FaltanDeclaraciones(ErrorCuenta):
    """Cuenta nueva sin declaración de mayoría de edad o sin aceptar T&C."""

    codigo = "faltan_declaraciones"


class CuentaInactiva(ErrorCuenta):
    codigo = "cuenta_inactiva"


class CuentaGoogleEnConflicto(ErrorCuenta):
    codigo = "cuenta_google_en_conflicto"


class EnlaceRecuperacionInvalido(ErrorCuenta):
    codigo = "enlace_invalido"


# ---------------------------------------------------------------------
# Registro e inicio de sesión
# ---------------------------------------------------------------------
def registrar_usuario(*, email, nombre, password):
    """Crea un estudiante con correo y contraseña (RF01).

    La validación de las declaraciones la hace quien llama (serializer
    o formulario); acá se registran como aceptadas en este momento.
    """
    return Usuario.objects.create_user(
        email=email,
        password=password,
        nombre=nombre,
        declara_mayor_18=True,
        acepta_terminos_en=timezone.now(),
    )


def ingresar_con_google(identidad, *, declara_mayor_18, acepta_terminos):
    """Devuelve ``(usuario, creado)`` para una identidad de Google.

    1. Si ya hay un usuario con ese ``google_sub``, es ese.
    2. Si hay un usuario con el mismo correo, se le vincula Google.
    3. Si no existe, se crea, siempre que haya declarado ser mayor de
       18 años y aceptado los Términos y Condiciones.
    """
    usuario = Usuario.objects.filter(google_sub=identidad.sub).first()
    creado = False

    if usuario is None:
        usuario = Usuario.objects.filter(
            email__iexact=identidad.email
        ).first()
        if usuario is not None:
            if usuario.google_sub and usuario.google_sub != identidad.sub:
                raise CuentaGoogleEnConflicto(
                    "Este correo ya está vinculado a otra cuenta de Google."
                )
            usuario.google_sub = identidad.sub
            usuario.save(update_fields=["google_sub"])

    if usuario is None:
        if not (declara_mayor_18 and acepta_terminos):
            raise FaltanDeclaraciones(
                "Para crear la cuenta tenés que declarar que sos mayor de "
                "18 años y aceptar los Términos y Condiciones."
            )
        usuario = Usuario.objects.create_user(
            email=identidad.email,
            nombre=identidad.nombre,
            google_sub=identidad.sub,
            declara_mayor_18=True,
            acepta_terminos_en=timezone.now(),
        )
        creado = True

    if not usuario.is_active:
        raise CuentaInactiva("La cuenta está desactivada.")

    # Cuentas viejas (ej. creadas desde el panel) que todavía no
    # aceptaron los T&C: se registra la aceptación si la envían.
    if acepta_terminos and not usuario.acepto_terminos:
        usuario.acepta_terminos_en = timezone.now()
        usuario.save(update_fields=["acepta_terminos_en"])

    return usuario, creado


# ---------------------------------------------------------------------
# Recuperación de contraseña (RF02)
# ---------------------------------------------------------------------
def enviar_recuperacion_contrasena(email):
    """Manda por correo el enlace para restablecer la contraseña.

    No informa si el correo existe (evita enumerar cuentas). Las cuentas
    solo de Google no tienen contraseña local y no reciben el correo.
    """
    usuario = Usuario.objects.filter(
        email__iexact=email, is_active=True
    ).first()
    if usuario is None or not usuario.has_usable_password():
        return

    uid = urlsafe_base64_encode(force_bytes(usuario.pk))
    token = default_token_generator.make_token(usuario)
    contexto = {
        "usuario": usuario,
        # Página del sitio web que pide la contraseña nueva y llama al
        # endpoint de restablecer (la arma apps.web).
        "enlace": f"{settings.SITIO_URL}/cuenta/restablecer/{uid}/{token}/",
        "validez_minutos": settings.PASSWORD_RESET_TIMEOUT // 60,
    }
    send_mail(
        subject="ESTUGUIA · Recuperar tu contraseña",
        message=render_to_string(
            "cuentas/correos/recuperar_contrasena.txt", contexto
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[usuario.email],
    )


def usuario_desde_enlace(uidb64, token):
    """Valida el enlace de recuperación y devuelve el usuario."""
    try:
        pk = force_str(urlsafe_base64_decode(uidb64))
        usuario = Usuario.objects.get(pk=pk, is_active=True)
    except (TypeError, ValueError, OverflowError, Usuario.DoesNotExist):
        usuario = None
    if usuario is None or not default_token_generator.check_token(
        usuario, token
    ):
        raise EnlaceRecuperacionInvalido(
            "El enlace no es válido o ya venció. Pedí uno nuevo."
        )
    return usuario


def restablecer_contrasena(usuario, nueva_contrasena):
    # Al cambiar la contraseña el token del enlace deja de ser válido.
    usuario.set_password(nueva_contrasena)
    usuario.save(update_fields=["password"])
