"""Validación de correos reales para el registro.

Se rechazan:
- direcciones mal escritas;
- dominios de correo descartable o temporal (``DOMINIOS_DESCARTABLES``,
  también sus subdominios);
- dominios sin registros MX ni A (no pueden recibir correo).

La consulta DNS tiene un tiempo máximo corto. Si no hay red o el
servidor DNS no responde, no se bloquea el registro: el enlace de
activación igual confirma que el correo existe.
"""
import logging

import dns.exception
import dns.resolver

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

logger = logging.getLogger(__name__)

DOMINIOS_DESCARTABLES = frozenset({
    "10minutemail.com", "10minutemail.net", "20minutemail.com",
    "33mail.com", "anonaddy.me", "burnermail.io", "discard.email",
    "dispostable.com", "dropmail.me", "emailondeck.com", "fakeinbox.com",
    "fakemail.net", "getairmail.com", "getnada.com", "guerrillamail.biz",
    "guerrillamail.com", "guerrillamail.de", "guerrillamail.info",
    "guerrillamail.net", "guerrillamail.org", "guerrillamailblock.com",
    "harakirimail.com", "inboxkitten.com", "incognitomail.org",
    "mail-temp.com", "mailcatch.com", "maildrop.cc", "mailinator.com",
    "mailinator.net", "mailinator2.com", "mailnesia.com", "mailpoof.com",
    "mailsac.com", "mintemail.com", "mohmal.com", "moakt.com",
    "mytemp.email", "nada.email", "sharklasers.com", "spam4.me",
    "spamgourmet.com", "temp-mail.io", "temp-mail.org", "tempail.com",
    "tempmail.com", "tempmail.dev", "tempmail.net", "tempmailo.com",
    "tempr.email", "throwawaymail.com", "trashmail.com", "trashmail.de",
    "trashmail.net", "yopmail.com", "yopmail.fr", "yopmail.net",
})

ERROR_SINTAXIS = "Ingresá un correo electrónico válido."
ERROR_DESCARTABLE = (
    "No aceptamos correos temporales o descartables. Usá tu correo "
    "personal."
)
ERROR_DOMINIO = (
    "El dominio de ese correo no recibe mensajes. Revisá que esté bien "
    "escrito."
)


def dominio_de(email):
    return email.rsplit("@", 1)[-1].strip().lower().rstrip(".")


def es_descartable(dominio):
    """El dominio o alguno de sus dominios padre es descartable."""
    partes = dominio.split(".")
    return any(
        ".".join(partes[i:]) in DOMINIOS_DESCARTABLES
        for i in range(len(partes) - 1)
    )


def dominio_recibe_correo(dominio):
    """True si tiene MX (o A de respaldo); None si no se pudo consultar.

    False solo cuando el DNS responde que no existe o que no tiene MX ni A.
    """
    try:
        # Sin configuración DNS en la máquina, el constructor ya falla.
        resolver = dns.resolver.Resolver()
        resolver.lifetime = settings.CORREO_DNS_TIMEOUT_SEGUNDOS
        resolver.timeout = settings.CORREO_DNS_TIMEOUT_SEGUNDOS
        for tipo in ("MX", "A"):
            try:
                if resolver.resolve(dominio, tipo):
                    return True
            except dns.resolver.NoAnswer:
                continue
        return False
    except dns.resolver.NXDOMAIN:
        return False
    except (dns.exception.DNSException, OSError):
        # Sin red, timeout o sin servidores: no se bloquea.
        logger.warning("No se pudo consultar el DNS de %s", dominio)
        return None


def validar_correo_real(email):
    """Lanza ``ValidationError`` si el correo no puede ser real."""
    email = (email or "").strip()
    try:
        validate_email(email)
    except ValidationError:
        raise ValidationError(ERROR_SINTAXIS, code="sintaxis")
    dominio = dominio_de(email)
    if es_descartable(dominio):
        raise ValidationError(ERROR_DESCARTABLE, code="descartable")
    if settings.CORREO_VERIFICAR_DNS and dominio_recibe_correo(
        dominio
    ) is False:
        raise ValidationError(ERROR_DOMINIO, code="sin_mx")
