"""Favoritos (RF09) y solicitudes de información (RF10, CU08).

Cada favorito nuevo y cada solicitud registran su evento de uso para los
indicadores de popularidad (RF13). Un lead requiere consentimiento
expreso y revocable (Sección 6.5) y solo se genera para institutos con un
convenio vigente de captación o piloto; para el resto se muestran sus
canales oficiales (RF11). El envío del lead por correo queda pendiente:
la solicitud se guarda en estado "pendiente de envío".
"""
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio
from apps.estadisticas import services as estadisticas
from apps.estadisticas.models import EventoUso

from .models import Favorito, Lead

LEADS_ACTIVOS = (Lead.Estado.PENDIENTE, Lead.Estado.ENVIADO)


class SolicitudNoPermitida(Exception):
    """No se puede generar el lead (sin convenio, sin consentimiento...)."""


def acepta_leads(instituto):
    """El instituto tiene un convenio vigente que habilita leads."""
    return Convenio.objects.filter(
        instituto=instituto,
        estado=Convenio.Estado.VIGENTE,
        tipo__in=Convenio.TIPOS_CON_LEADS,
    ).exists()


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
    """Crea el lead con el consentimiento expreso del usuario.

    Devuelve ``(lead, creado)``. Lanza ``SolicitudNoPermitida``.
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
        return existente, False
    lead = Lead.objects.create(
        usuario=usuario, carrera=carrera, consentimiento_en=timezone.now()
    )
    estadisticas.registrar_interaccion(
        usuario, carrera, EventoUso.Tipo.SOLICITUD_INFORMACION
    )
    return lead, True


def revocar_consentimiento(lead):
    """Revoca el consentimiento de un lead. Devuelve False si ya estaba
    revocado."""
    return bool(
        Lead.objects.filter(pk=lead.pk)
        .exclude(estado=Lead.Estado.REVOCADO)
        .update(estado=Lead.Estado.REVOCADO, revocado_en=timezone.now())
    )
