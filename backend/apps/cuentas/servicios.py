"""Reglas de negocio de las cuentas de usuario.

Las usan la API (``apps.api``) y, más adelante, el sitio web
(``apps.web``), para que ambos registren e identifiquen usuarios igual.

Reglas (RF01, RF02, Sección 6.5):
- Para crear una cuenta hay que declarar ser mayor de 18 años y aceptar
  los Términos y Condiciones; la fecha de aceptación queda guardada.
- Una cuenta de Google se vincula por ``google_sub``; si ya existe una
  cuenta con el mismo correo (verificado por Google), se vinculan. Si esa
  cuenta esperaba la verificación del correo, Google la activa.
- Registro web con correo y contraseña: la cuenta queda inactiva hasta
  abrir el enlace firmado que llega por correo (vence a las
  ``ACTIVACION_VALIDEZ_HORAS``). El reenvío tiene una espera mínima y un
  tope por hora.
"""
import logging

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .models import Usuario

logger = logging.getLogger(__name__)
SAL_ACTIVACION = "cuentas.activacion"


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


class EnlaceActivacionInvalido(ErrorCuenta):
    codigo = "enlace_activacion_invalido"

    def __init__(self, mensaje, email=""):
        super().__init__(mensaje)
        # Si el enlace venció se conoce el correo y se ofrece reenviarlo.
        self.email = email


class EnlaceActivacionVencido(EnlaceActivacionInvalido):
    codigo = "enlace_activacion_vencido"


# ---------------------------------------------------------------------
# Registro e inicio de sesión
# ---------------------------------------------------------------------
def registrar_usuario(*, email, nombre, password, verificar_correo=False):
    """Crea un estudiante con correo y contraseña (RF01).

    La validación de las declaraciones la hace quien llama (serializer
    o formulario); acá se registran como aceptadas en este momento.
    Con ``verificar_correo`` la cuenta queda inactiva y se manda el
    enlace de activación. Si el correo no sale (SMTP caído o sin
    configurar), la cuenta queda igual pendiente y se puede pedir el
    reenvío; ``usuario.activacion_enviada`` dice si salió.
    """
    usuario = Usuario.objects.create_user(
        email=email.lower(),
        password=password,
        nombre=nombre,
        declara_mayor_18=True,
        acepta_terminos_en=timezone.now(),
        is_active=not verificar_correo,
        verificacion_pendiente=verificar_correo,
    )
    usuario.activacion_enviada = False
    if verificar_correo:
        usuario.activacion_enviada = _enviar_activacion_seguro(usuario)
        # Solo cuenta para la espera del reenvío si el correo salió: si
        # falló, se puede reintentar enseguida.
        if usuario.activacion_enviada:
            _marcar_envio(usuario.email)
    return usuario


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

    if usuario is not None and usuario.verificacion_pendiente:
        # Google ya verificó el correo: se activa la cuenta pendiente.
        _activar(usuario)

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
    try:
        send_mail(
            subject="ESTUGUIA · Recuperar tu contraseña",
            message=render_to_string(
                "cuentas/correos/recuperar_contrasena.txt", contexto
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[usuario.email],
        )
    except Exception:
        # Misma respuesta exista o no la cuenta: el fallo solo se registra.
        logger.exception(
            "No se pudo enviar la recuperación de contraseña a %s",
            usuario.pk,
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


# ---------------------------------------------------------------------
# Activación de la cuenta (verificación del correo)
# ---------------------------------------------------------------------
def token_activacion(usuario):
    """Enlace firmado con la cuenta y su correo (vence según settings)."""
    return signing.dumps(
        {"u": usuario.pk, "e": usuario.email.lower()}, salt=SAL_ACTIVACION
    )


def enlace_activacion(usuario):
    return settings.SITIO_URL + reverse(
        "web:activar_cuenta", args=[token_activacion(usuario)]
    )


def enviar_activacion(usuario):
    """Manda el correo con el enlace para activar la cuenta."""
    send_mail(
        subject="ESTUGUIA · Activá tu cuenta",
        message=render_to_string(
            "cuentas/correos/activar_cuenta.txt",
            {
                "usuario": usuario,
                "enlace": enlace_activacion(usuario),
                "validez_horas": settings.ACTIVACION_VALIDEZ_HORAS,
            },
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[usuario.email],
    )


def _enviar_activacion_seguro(usuario):
    """Como ``enviar_activacion``, pero registra el fallo y devuelve
    ``False`` en vez de propagarlo."""
    try:
        enviar_activacion(usuario)
    except Exception:
        logger.exception("No se pudo enviar la activación a %s", usuario.pk)
        return False
    return True


def usuario_de_token_activacion(token):
    """Valida el enlace y devuelve el usuario (sin activarlo todavía).

    Lanza ``EnlaceActivacionVencido`` o ``EnlaceActivacionInvalido``.
    """
    try:
        datos = signing.loads(
            token, salt=SAL_ACTIVACION,
            max_age=settings.ACTIVACION_VALIDEZ_HORAS * 3600,
        )
    except signing.SignatureExpired:
        email = ""
        try:
            email = signing.loads(token, salt=SAL_ACTIVACION).get("e", "")
        except signing.BadSignature:
            pass
        raise EnlaceActivacionVencido(
            "El enlace de activación venció. Pedí uno nuevo.", email=email
        )
    except signing.BadSignature:
        raise EnlaceActivacionInvalido(
            "El enlace de activación no es válido. Pedí uno nuevo."
        )
    usuario = Usuario.objects.filter(
        pk=datos.get("u"), email__iexact=datos.get("e", "")
    ).first()
    # Una cuenta desactivada por el equipo no se reactiva con el enlace.
    if usuario is None or not (
        usuario.is_active or usuario.verificacion_pendiente
    ):
        raise EnlaceActivacionInvalido(
            "El enlace de activación no es válido. Pedí uno nuevo."
        )
    return usuario


def _activar(usuario):
    usuario.is_active = True
    usuario.verificacion_pendiente = False
    usuario.save(update_fields=["is_active", "verificacion_pendiente"])


def activar_con_token(token):
    """Activa la cuenta del enlace. Devuelve ``(usuario, activada)``;
    ``activada`` es False si ya estaba activa."""
    usuario = usuario_de_token_activacion(token)
    with transaction.atomic():
        usuario = Usuario.objects.select_for_update().get(pk=usuario.pk)
        if not usuario.verificacion_pendiente:
            return usuario, False
        _activar(usuario)
    return usuario, True


def _clave_espera(email):
    return f"cuentas:activacion:espera:{email.lower()}"


def _clave_hora(email):
    return f"cuentas:activacion:hora:{email.lower()}"


def _marcar_envio(email):
    cache.set(
        _clave_espera(email), True, settings.ACTIVACION_REENVIO_SEGUNDOS
    )
    clave = _clave_hora(email)
    if cache.add(clave, 1, 3600) is False:
        try:
            cache.incr(clave)
        except ValueError:
            cache.set(clave, 1, 3600)


def reenviar_activacion(email):
    """Reenvía el enlace si hay una cuenta pendiente con ese correo.

    Devuelve ``(enviado, limitado)``. Para no revelar qué correos tienen
    cuenta, la espera entre pedidos se aplica exista o no la cuenta.
    """
    email = (email or "").strip().lower()
    if not email:
        return False, False
    if cache.get(_clave_espera(email)) or (
        cache.get(_clave_hora(email), 0)
        >= settings.ACTIVACION_REENVIOS_POR_HORA
    ):
        return False, True
    _marcar_envio(email)
    usuario = Usuario.objects.filter(
        email__iexact=email, verificacion_pendiente=True
    ).first()
    if usuario is None:
        return False, False
    if not _enviar_activacion_seguro(usuario):
        return False, False
    return True, False


def cuenta_pendiente(email, password):
    """La cuenta existe, espera verificación y la contraseña es correcta.

    Sirve para explicar por qué no se puede ingresar sin revelar cuentas
    a quien no sabe la contraseña.
    """
    usuario = Usuario.objects.filter(
        email__iexact=(email or "").strip(), verificacion_pendiente=True
    ).first()
    return bool(usuario and usuario.check_password(password or ""))
