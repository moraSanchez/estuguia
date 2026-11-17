"""Favoritos (RF09) y solicitudes de información (RF10, CU08, CU15).

Cada favorito nuevo y cada solicitud registran su evento de uso para los
indicadores de popularidad (RF13). Un lead requiere consentimiento
expreso y revocable (Sección 6.5) y solo se genera para institutos con un
convenio vigente de captación o piloto; para el resto se muestran sus
canales oficiales (RF11).

Envío (CU15): el lead se manda por correo al contacto del convenio en el
momento en que se pide. Si el envío falla queda en "error de envío", se
avisa a las administradoras y se reintenta con el comando
``reenviar_leads`` o desde el admin (CU08, flujo 5a). Al instituto solo
le llegan el nombre, el correo y la carrera de la persona.
"""
import logging

from django.conf import settings
from django.core.mail import EmailMessage, send_mail
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio
from apps.estadisticas import services as estadisticas
from apps.estadisticas.models import EventoUso

from .models import Favorito, Lead

logger = logging.getLogger(__name__)

# Una solicitud con error de envío sigue activa: se reintenta, no se duplica.
LEADS_ACTIVOS = (
    Lead.Estado.PENDIENTE, Lead.Estado.ENVIADO, Lead.Estado.ERROR_ENVIO
)
ESTADOS_A_ENVIAR = (Lead.Estado.PENDIENTE, Lead.Estado.ERROR_ENVIO)


class SolicitudNoPermitida(Exception):
    """No se puede generar el lead (sin convenio, sin consentimiento...)."""


def convenio_para_leads(instituto):
    """Convenio vigente más reciente que habilita leads, o None."""
    return Convenio.objects.filter(
        instituto=instituto,
        estado=Convenio.Estado.VIGENTE,
        tipo__in=Convenio.TIPOS_CON_LEADS,
    ).order_by("-fecha_inicio", "-pk").first()


def acepta_leads(instituto):
    """El instituto tiene un convenio vigente que habilita leads."""
    return convenio_para_leads(instituto) is not None


def es_favorita(usuario, carrera):
    return usuario.is_authenticated and Favorito.objects.filter(
        usuario=usuario, carrera=carrera
    ).exists()


def alternar_favorito(usuario, carrera):
    """Guarda la carrera o la quita. Devuelve True si quedó guardada."""
    eliminados, _ = Favorito.objects.filter(
        usuario=usuario, carrera=carrera
    ).delete()
    if eliminados:
        return False
    try:
        with transaction.atomic():
            Favorito.objects.create(usuario=usuario, carrera=carrera)
    except IntegrityError:
        # Doble clic: otro pedido ya la guardó.
        return True
    estadisticas.registrar_interaccion(
        usuario, carrera, EventoUso.Tipo.FAVORITO
    )
    return True


def lead_activo(usuario, carrera):
    if not usuario.is_authenticated:
        return None
    return Lead.objects.filter(
        usuario=usuario, carrera=carrera, estado__in=LEADS_ACTIVOS
    ).first()


def solicitar_informacion(usuario, carrera, *, consentimiento):
    """Crea el lead con el consentimiento expreso del usuario y lo envía.

    Devuelve ``(lead, creado)``; ``lead.estado`` dice si se pudo enviar.
    Si ya había una solicitud con error de envío, la reintenta.
    Lanza ``SolicitudNoPermitida``.
    """
    if not consentimiento:
        raise SolicitudNoPermitida(
            "Para enviar tu solicitud tenés que autorizar que compartamos "
            "tus datos con el instituto."
        )
    if carrera.estado != Carrera.Estado.PUBLICADA:
        raise SolicitudNoPermitida("La carrera no está disponible.")
    if not acepta_leads(carrera.instituto):
        raise SolicitudNoPermitida(
            "Este instituto todavía no recibe solicitudes desde ESTUGUIA. "
            "Usá sus canales oficiales de contacto."
        )
    existente = lead_activo(usuario, carrera)
    if existente is not None:
        if existente.estado == Lead.Estado.ERROR_ENVIO:
            enviar_lead(existente)
            existente.refresh_from_db()
        return existente, False
    lead = Lead.objects.create(
        usuario=usuario, carrera=carrera, consentimiento_en=timezone.now()
    )
    estadisticas.registrar_interaccion(
        usuario, carrera, EventoUso.Tipo.SOLICITUD_INFORMACION
    )
    enviar_lead(lead)
    lead.refresh_from_db()
    return lead, True


# ---------------------------------------------------------------------
# Envío por correo (CU15)
# ---------------------------------------------------------------------
def _lead_completo(lead):
    return Lead.objects.select_related(
        "usuario", "carrera__instituto"
    ).get(pk=lead.pk)


def _pasar_a(lead, estado, desde):
    """Cambia el estado solo si sigue en uno de ``desde``.

    Evita pisar una revocación hecha mientras se mandaba el correo.
    """
    return bool(
        Lead.objects.filter(pk=lead.pk, estado__in=desde).update(
            estado=estado
        )
    )


def enviar_lead(lead):
    """Manda la solicitud al contacto del convenio del instituto.

    Solo envía leads pendientes o con error y con el consentimiento
    vigente. Devuelve True si el correo salió.
    """
    lead = _lead_completo(lead)
    if lead.estado not in ESTADOS_A_ENVIAR or lead.revocado_en:
        return False
    instituto = lead.carrera.instituto
    convenio = convenio_para_leads(instituto)
    if convenio is None:
        # El convenio venció entre el pedido y el envío: no se comparte.
        _pasar_a(lead, Lead.Estado.ERROR_ENVIO, ESTADOS_A_ENVIAR)
        _avisar_error_a_administradoras(
            lead, "El instituto ya no tiene un convenio vigente con leads."
        )
        return False

    contexto = {
        "lead": lead,
        "usuario": lead.usuario,
        "carrera": lead.carrera,
        "instituto": instituto,
    }
    correo = EmailMessage(
        subject=(
            f"ESTUGUIA · Solicitud de información: {lead.carrera.nombre}"
        ),
        body=render_to_string("interacciones/correos/lead.txt", contexto),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[convenio.email_contacto],
        # El instituto puede responderle directo a la persona.
        reply_to=[lead.usuario.email],
    )
    try:
        correo.send(fail_silently=False)
    except Exception as error:  # SMTP caído, credenciales, etc.
        logger.exception("No se pudo enviar el lead %s", lead.pk)
        _pasar_a(lead, Lead.Estado.ERROR_ENVIO, ESTADOS_A_ENVIAR)
        _avisar_error_a_administradoras(lead, str(error))
        return False

    if not _pasar_a(lead, Lead.Estado.ENVIADO, ESTADOS_A_ENVIAR):
        # Se revocó mientras se enviaba: se avisa al instituto.
        _avisar_revocacion(_lead_completo(lead), convenio)
    return True


def reenviar_leads_con_error():
    """Reintenta los leads con error de envío. Devuelve (enviados,
    fallidos)."""
    enviados = fallidos = 0
    for lead in Lead.objects.filter(
        estado=Lead.Estado.ERROR_ENVIO, revocado_en__isnull=True
    ):
        if enviar_lead(lead):
            enviados += 1
        else:
            fallidos += 1
    return enviados, fallidos


def _correos_de_administradoras():
    from apps.cuentas.models import Usuario

    return list(
        Usuario.objects.filter(is_active=True)
        .filter(rol=Usuario.Rol.ADMINISTRADORA)
        .values_list("email", flat=True)
    )


def _avisar_error_a_administradoras(lead, motivo):
    """CU08, flujo 5a: el equipo se entera de que un lead no salió."""
    destinatarios = _correos_de_administradoras()
    if not destinatarios:
        return
    try:
        send_mail(
            subject=f"ESTUGUIA · No se pudo enviar el lead #{lead.pk}",
            message=render_to_string(
                "interacciones/correos/error_envio.txt",
                {"lead": lead, "motivo": motivo},
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=destinatarios,
        )
    except Exception:
        logger.exception("Tampoco se pudo avisar del error del lead %s",
                         lead.pk)


def _avisar_revocacion(lead, convenio=None):
    """Pide al instituto que deje de usar los datos (Ley 25.326)."""
    convenio = convenio or convenio_para_leads(lead.carrera.instituto)
    if convenio is None:
        return False
    try:
        send_mail(
            subject=(
                "ESTUGUIA · Consentimiento revocado: "
                f"{lead.carrera.nombre}"
            ),
            message=render_to_string(
                "interacciones/correos/revocacion.txt",
                {"lead": lead, "instituto": lead.carrera.instituto},
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[convenio.email_contacto],
        )
    except Exception:
        logger.exception("No se pudo avisar la revocación del lead %s",
                         lead.pk)
        return False
    return True


def revocar_consentimiento(lead):
    """Revoca el consentimiento de un lead. Devuelve False si ya estaba
    revocado.

    Si el lead ya se había enviado, se avisa al instituto para que deje
    de usar los datos de la persona.
    """
    with transaction.atomic():
        lead = (
            Lead.objects.select_for_update()
            .filter(pk=lead.pk)
            .exclude(estado=Lead.Estado.REVOCADO)
            .first()
        )
        if lead is None:
            return False
        ya_enviado = lead.estado == Lead.Estado.ENVIADO
        lead.estado = Lead.Estado.REVOCADO
        lead.revocado_en = timezone.now()
        lead.save(update_fields=["estado", "revocado_en"])
    if ya_enviado:
        _avisar_revocacion(_lead_completo(lead))
    return True
