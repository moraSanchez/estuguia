"""Favoritos (RF09) y solicitudes de información (RF10, CU08, CU15).

Cada favorito nuevo y cada solicitud registran su evento de uso para los
indicadores de popularidad (RF13). Un lead requiere consentimiento
expreso y revocable (Sección 6.5) y solo se genera para institutos con un
convenio vigente de captación o piloto; para el resto se muestran sus
canales oficiales (RF11).

Envío (CU15): el lead se manda por correo al contacto del convenio en el
momento en que se pide, con un enlace propio (token) para responder
desde ESTUGUIA. Si el envío falla queda en "error de envío", se
avisa a las administradoras y se reintenta con el comando
``reenviar_leads`` o desde el admin (CU08, flujo 5a). Al instituto solo
le llegan el nombre, el correo y la carrera de la persona (y su consulta,
si escribió una).

Con ``LEADS_ENVIO_SIMULADO`` (modo desarrollo) no sale ningún correo a los
institutos: se simulan la solicitud, los mensajes y el aviso de
revocación, y el resto del circuito sigue igual.

Hilo de consulta: la persona y el instituto conversan dentro de la
plataforma. Ciclo de vida: enviado → visto por el instituto (al abrir
el enlace) → en conversación (al responder) → cerrado. Si la persona
revoca el consentimiento, el hilo queda bloqueado y el enlace deja de
mostrar sus datos.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage, send_mail
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.db.models import Count, Max, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio
from apps.estadisticas import services as estadisticas
from apps.estadisticas.models import EventoUso

from .models import Favorito, Lead, MensajeLead

logger = logging.getLogger(__name__)

# Una solicitud con error de envío sigue activa: se reintenta, no se duplica.
LEADS_ACTIVOS = (
    Lead.Estado.PENDIENTE,
    Lead.Estado.ENVIADO,
    Lead.Estado.VISTO,
    Lead.Estado.EN_CONVERSACION,
    Lead.Estado.ERROR_ENVIO,
)
ESTADOS_A_ENVIAR = (Lead.Estado.PENDIENTE, Lead.Estado.ERROR_ENVIO)
# El instituto ya recibió los datos de la persona.
ESTADOS_ENTREGADOS = (
    Lead.Estado.ENVIADO,
    Lead.Estado.VISTO,
    Lead.Estado.EN_CONVERSACION,
    Lead.Estado.CERRADO,
)
# Se pueden mandar mensajes nuevos.
ESTADOS_HILO_ABIERTO = (
    Lead.Estado.ENVIADO, Lead.Estado.VISTO, Lead.Estado.EN_CONVERSACION
)
LARGO_MAXIMO_MENSAJE = 2000


class SolicitudNoPermitida(Exception):
    """No se puede generar el lead (sin convenio, sin consentimiento...)."""


class MensajeNoPermitido(Exception):
    """No se puede escribir en el hilo (revocado, cerrado, ajeno...)."""


def envio_simulado():
    """Los correos a los institutos se simulan (modo desarrollo)."""
    return settings.LEADS_ENVIO_SIMULADO


def _mandar_a_instituto(lead, correo):
    """Único punto de salida de los correos a los institutos."""
    if envio_simulado():
        logger.info(
            "Envío simulado: no se mandó el correo del lead %s", lead.pk
        )
        return
    correo.send(fail_silently=False)


def _vencimiento_token():
    return timezone.now() + timedelta(
        days=settings.LEAD_TOKEN_VIGENCIA_DIAS
    )


def _limpiar_cuerpo(cuerpo, error=MensajeNoPermitido, obligatorio=True):
    cuerpo = (cuerpo or "").strip()
    if obligatorio and not cuerpo:
        raise error("Escribí un mensaje.")
    if len(cuerpo) > LARGO_MAXIMO_MENSAJE:
        raise error(
            f"El mensaje no puede superar los {LARGO_MAXIMO_MENSAJE} "
            "caracteres."
        )
    return cuerpo


def enlace_instituto(lead):
    """Enlace con token para que el instituto lea y responda."""
    return settings.SITIO_URL + reverse(
        "web:consulta_instituto", args=[lead.token_acceso]
    )


def enlace_estudiante(lead):
    """Enlace al hilo en «Mis consultas»."""
    return settings.SITIO_URL + reverse("web:mi_consulta", args=[lead.pk])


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


def solicitar_informacion(usuario, carrera, *, consentimiento, consulta=""):
    """Crea el lead con el consentimiento expreso del usuario y lo envía.

    Si la persona escribió una consulta, queda como primer mensaje del
    hilo. Devuelve ``(lead, creado)``; ``lead.estado`` dice si se pudo
    enviar. Si ya había una solicitud con error de envío, la reintenta.
    Lanza ``SolicitudNoPermitida``.
    """
    consulta = _limpiar_cuerpo(
        consulta, error=SolicitudNoPermitida, obligatorio=False
    )
    if not consentimiento:
        raise SolicitudNoPermitida(
            "Para enviar tu solicitud tenés que autorizar que compartamos "
            "tus datos con el instituto."
        )
    if carrera.estado != Carrera.Estado.PUBLICADA:
        raise SolicitudNoPermitida("La carrera no está disponible.")
    if not acepta_leads(carrera.instituto):
        raise SolicitudNoPermitida(
            "Este instituto todavía no recibe solicitudes desde EstuGuía. "
            "Usá sus canales oficiales de contacto."
        )
    existente = lead_activo(usuario, carrera)
    if existente is not None:
        if existente.estado == Lead.Estado.ERROR_ENVIO:
            enviar_lead(existente)
            existente.refresh_from_db()
        return existente, False
    with transaction.atomic():
        lead = Lead.objects.create(
            usuario=usuario,
            carrera=carrera,
            consentimiento_en=timezone.now(),
            token_vence_en=_vencimiento_token(),
        )
        if consulta:
            MensajeLead.objects.create(
                lead=lead,
                remitente_tipo=MensajeLead.Remitente.ESTUDIANTE,
                cuerpo=consulta,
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
    vigente. Devuelve True si el correo salió (o se simuló).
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
        "consulta": lead.mensajes.filter(
            remitente_tipo=MensajeLead.Remitente.ESTUDIANTE
        ).first(),
        "enlace": enlace_instituto(lead),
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
        _mandar_a_instituto(lead, correo)
    except Exception as error:  # SMTP caído, credenciales, etc.
        logger.exception("No se pudo enviar el lead %s", lead.pk)
        _pasar_a(lead, Lead.Estado.ERROR_ENVIO, ESTADOS_A_ENVIAR)
        _avisar_error_a_administradoras(lead, str(error))
        return False

    if not _pasar_a(lead, Lead.Estado.ENVIADO, ESTADOS_A_ENVIAR):
        # Se revocó mientras se enviaba: se avisa al instituto.
        _avisar_revocacion(_lead_completo(lead), convenio)
    else:
        # El enlace dura desde que el instituto lo recibe.
        Lead.objects.filter(pk=lead.pk).update(
            token_vence_en=_vencimiento_token()
        )
    return True


def reenviar_leads(leads):
    """Reenvía los leads elegidos por el equipo (admin y app).

    Solo salen los pendientes o con error. Devuelve el mensaje como
    ``(nivel, texto)``, con nivel ``exito`` o ``aviso``.
    """
    enviados = sum(
        enviar_lead(lead)
        for lead in leads.filter(estado__in=ESTADOS_A_ENVIAR)
    )
    texto = (
        f"Se enviaron {enviados} solicitud(es). Las enviadas o "
        "revocadas no se reenvían."
    )
    if enviados and envio_simulado():
        texto += " Envío simulado: no salió ningún correo al instituto."
    return "exito" if enviados else "aviso", texto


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
        _mandar_a_instituto(lead, EmailMessage(
            subject=(
                "ESTUGUIA · Consentimiento revocado: "
                f"{lead.carrera.nombre}"
            ),
            body=render_to_string(
                "interacciones/correos/revocacion.txt",
                {"lead": lead, "instituto": lead.carrera.instituto},
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[convenio.email_contacto],
        ))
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
        ya_enviado = lead.estado in ESTADOS_ENTREGADOS
        lead.estado = Lead.Estado.REVOCADO
        lead.revocado_en = timezone.now()
        # El enlace del instituto deja de mostrar los datos.
        lead.token_vence_en = lead.revocado_en
        lead.save(update_fields=["estado", "revocado_en", "token_vence_en"])
    if ya_enviado:
        _avisar_revocacion(_lead_completo(lead))
    return True


# ---------------------------------------------------------------------
# Hilo de consulta entre la persona y el instituto
# ---------------------------------------------------------------------
def lead_por_token(token):
    """Lead del enlace del instituto, o None si no existe."""
    return (
        Lead.objects.select_related("usuario", "carrera__instituto")
        .filter(token_acceso=token)
        .first()
    )


def instituto_puede_ver(lead, por_enlace=True):
    """El instituto puede ver los datos: entregado y sin revocar.

    Por el enlace del correo, además, el token tiene que estar vigente.
    Desde el panel institucional (cuenta autenticada) no se mira el token.
    """
    return (
        lead.estado in ESTADOS_ENTREGADOS
        and lead.revocado_en is None
        and (lead.token_vigente or not por_enlace)
    )


def hilo_abierto(lead):
    """Se pueden mandar mensajes nuevos en el hilo."""
    return lead.estado in ESTADOS_HILO_ABIERTO and lead.revocado_en is None


def registrar_apertura_instituto(lead, por_enlace=True):
    """El instituto abrió la consulta (enlace o panel): marca la apertura
    y lo leído.

    La primera apertura pasa el lead de «enviado» a «visto por el
    instituto» y guarda la fecha. Devuelve el lead actualizado.
    """
    if not instituto_puede_ver(lead, por_enlace):
        return lead
    ahora = timezone.now()
    Lead.objects.filter(pk=lead.pk, visto_en__isnull=True).update(
        visto_en=ahora
    )
    _pasar_a(lead, Lead.Estado.VISTO, (Lead.Estado.ENVIADO,))
    lead.mensajes.filter(
        remitente_tipo=MensajeLead.Remitente.ESTUDIANTE,
        leido_en__isnull=True,
    ).update(leido_en=ahora)
    return _lead_completo(lead)


def marcar_leidos_por_estudiante(lead):
    """La persona abrió el hilo: marca leídas las respuestas."""
    return lead.mensajes.filter(
        remitente_tipo=MensajeLead.Remitente.INSTITUTO,
        leido_en__isnull=True,
    ).update(leido_en=timezone.now())


def _lead_bloqueado(lead):
    return (
        Lead.objects.select_for_update()
        .select_related("usuario", "carrera__instituto")
        .get(pk=lead.pk)
    )


def responder_como_instituto(lead, cuerpo, por_enlace=True):
    """Respuesta del instituto desde su enlace o su panel.

    Pasa el lead a «en conversación» y avisa a la persona por correo.
    Lanza ``MensajeNoPermitido``.
    """
    cuerpo = _limpiar_cuerpo(cuerpo)
    with transaction.atomic():
        lead = _lead_bloqueado(lead)
        if not (
            instituto_puede_ver(lead, por_enlace) and hilo_abierto(lead)
        ):
            raise MensajeNoPermitido(
                "Esta consulta ya no admite respuestas."
            )
        mensaje = MensajeLead.objects.create(
            lead=lead,
            remitente_tipo=MensajeLead.Remitente.INSTITUTO,
            cuerpo=cuerpo,
        )
        ahora = timezone.now()
        lead.estado = Lead.Estado.EN_CONVERSACION
        lead.visto_en = lead.visto_en or ahora
        lead.save(update_fields=["estado", "visto_en"])
        # Responder implica haber leído lo anterior.
        lead.mensajes.filter(
            remitente_tipo=MensajeLead.Remitente.ESTUDIANTE,
            leido_en__isnull=True,
        ).update(leido_en=ahora)
    _avisar_respuesta_a_estudiante(mensaje)
    return mensaje


def enviar_mensaje_estudiante(lead, usuario, cuerpo):
    """Mensaje de la persona en su propio hilo.

    Solo la dueña del lead puede escribir, con el consentimiento vigente
    y el convenio del instituto activo. Renueva el enlace del instituto y
    le avisa por correo. Lanza ``MensajeNoPermitido``.
    """
    cuerpo = _limpiar_cuerpo(cuerpo)
    with transaction.atomic():
        lead = _lead_bloqueado(lead)
        if lead.usuario_id != usuario.pk:
            raise MensajeNoPermitido("Esta consulta no es tuya.")
        if lead.estado == Lead.Estado.REVOCADO or lead.revocado_en:
            raise MensajeNoPermitido(
                "Revocaste el permiso de esta solicitud: la conversación "
                "quedó cerrada."
            )
        if not hilo_abierto(lead):
            raise MensajeNoPermitido(
                "Esta consulta no admite mensajes nuevos."
            )
        convenio = convenio_para_leads(lead.carrera.instituto)
        if convenio is None:
            raise MensajeNoPermitido(
                "El instituto ya no recibe consultas desde EstuGuía. Usá "
                "sus canales oficiales de contacto."
            )
        mensaje = MensajeLead.objects.create(
            lead=lead,
            remitente_tipo=MensajeLead.Remitente.ESTUDIANTE,
            cuerpo=cuerpo,
        )
        lead.token_vence_en = _vencimiento_token()
        lead.save(update_fields=["token_vence_en"])
    _avisar_mensaje_a_instituto(mensaje, convenio)
    return mensaje


def cerrar_consulta(lead, usuario):
    """La persona da por terminada la conversación. Devuelve False si ya
    no estaba abierta."""
    actualizados = Lead.objects.filter(
        pk=lead.pk, usuario=usuario, estado__in=ESTADOS_HILO_ABIERTO
    ).update(estado=Lead.Estado.CERRADO, cerrado_en=timezone.now())
    return bool(actualizados)


def avisos_sin_leer(usuario):
    """Los dos puntos rojos de la barra, en una sola consulta a la base.

    ``consultas``: como ``consultas_sin_leer``. ``comunidad``: respuestas
    sin leer en publicaciones propias
    (``comunidad.selectors.notificaciones_sin_leer``).
    """
    from apps.comunidad.selectors import notificaciones
    from apps.cuentas.models import Usuario

    mensajes = MensajeLead.objects.filter(
        lead__usuario=OuterRef("pk"),
        remitente_tipo=MensajeLead.Remitente.INSTITUTO,
        leido_en__isnull=True,
    )
    avisos = notificaciones(usuario).filter(
        destinatario=OuterRef("pk"), leida=False
    )
    consulta = Usuario.objects.filter(pk=usuario.pk).annotate(
        consultas=_cantidad(mensajes, "lead__usuario"),
        comunidad=_cantidad(avisos, "destinatario"),
    ).values("consultas", "comunidad")
    if connection.in_atomic_block:
        # Dentro de una transacción, un error la deja inutilizable: no se
        # puede seguir como si nada.
        return consulta.first() or {"consultas": 0, "comunidad": 0}
    try:
        fila = consulta.first()
    except DatabaseError:
        # Un punto rojo nunca tira la página (ej. el deploy del 20/12/2026,
        # con el código nuevo antes que su migración). Sin sesión de
        # transacción, la conexión sigue sana para el resto del pedido.
        logger.exception("No se pudieron contar los avisos de la barra.")
        return {"consultas": consultas_sin_leer(usuario), "comunidad": 0}
    return fila or {"consultas": 0, "comunidad": 0}


def _cantidad(queryset, por):
    """COUNT de ``queryset`` como subconsulta (0 si no hay filas)."""
    return Coalesce(
        Subquery(
            queryset.order_by().values(por).annotate(n=Count("pk"))
            .values("n")
        ),
        0,
    )


def consultas_sin_leer(usuario):
    """Respuestas del instituto que la persona todavía no leyó."""
    if not usuario.is_authenticated:
        return 0
    return MensajeLead.objects.filter(
        lead__usuario=usuario,
        remitente_tipo=MensajeLead.Remitente.INSTITUTO,
        leido_en__isnull=True,
    ).count()


def consultas_del_instituto(instituto):
    """Consultas que el instituto puede ver en su panel.

    Solo las entregadas y con el consentimiento vigente; la de actividad
    más reciente primero. Cada una trae ``sin_leer`` (mensajes de la
    persona sin leer), ``cantidad_mensajes``, ``ultima_actividad`` y
    ``sin_responder``.
    """
    estudiante = Q(
        mensajes__remitente_tipo=MensajeLead.Remitente.ESTUDIANTE
    )
    consultas = list(
        Lead.objects.filter(
            carrera__instituto=instituto,
            estado__in=ESTADOS_ENTREGADOS,
            revocado_en__isnull=True,
        )
        .select_related("usuario", "carrera")
        .annotate(
            sin_leer=Count(
                "mensajes",
                filter=estudiante & Q(mensajes__leido_en__isnull=True),
            ),
            cantidad_mensajes=Count("mensajes"),
            ultima_actividad=Coalesce(
                Max("mensajes__creado_en"), "consentimiento_en"
            ),
            ultima_de_estudiante=Max(
                "mensajes__creado_en", filter=estudiante
            ),
            ultima_de_instituto=Max(
                "mensajes__creado_en",
                filter=Q(
                    mensajes__remitente_tipo=MensajeLead.Remitente.INSTITUTO
                ),
            ),
        )
        .order_by("-ultima_actividad", "-pk")
    )
    for lead in consultas:
        # Abierta y sin respuesta del instituto a lo último que escribió
        # la persona (o sin ninguna respuesta todavía).
        lead.sin_responder = hilo_abierto(lead) and (
            lead.ultima_de_instituto is None
            or (
                lead.ultima_de_estudiante is not None
                and lead.ultima_de_estudiante > lead.ultima_de_instituto
            )
        )
    return consultas


def pendiente_del_instituto(lead):
    """Si una de ``consultas_del_instituto`` espera al instituto: no la
    abrió o tiene mensajes sin leer (regla de la función de abajo)."""
    return lead.estado == Lead.Estado.ENVIADO or lead.sin_leer > 0


def consultas_pendientes_del_instituto(instituto):
    """Consultas que el instituto no abrió o con mensajes sin leer."""
    if instituto is None:
        return 0
    return (
        Lead.objects.filter(
            carrera__instituto=instituto,
            estado__in=ESTADOS_ENTREGADOS,
            revocado_en__isnull=True,
        )
        .filter(
            Q(estado=Lead.Estado.ENVIADO)
            | Q(
                mensajes__remitente_tipo=MensajeLead.Remitente.ESTUDIANTE,
                mensajes__leido_en__isnull=True,
            )
        )
        .distinct()
        .count()
    )


def _avisar_respuesta_a_estudiante(mensaje):
    lead = _lead_completo(mensaje.lead)
    try:
        send_mail(
            subject=(
                f"ESTUGUIA · {lead.carrera.instituto.nombre} respondió tu "
                "consulta"
            ),
            message=render_to_string(
                "interacciones/correos/respuesta_instituto.txt",
                {
                    "lead": lead,
                    "mensaje": mensaje,
                    "enlace": enlace_estudiante(lead),
                },
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[lead.usuario.email],
        )
    except Exception:
        logger.exception("No se pudo avisar la respuesta del lead %s",
                         lead.pk)


def _avisar_mensaje_a_instituto(mensaje, convenio):
    lead = _lead_completo(mensaje.lead)
    try:
        _mandar_a_instituto(lead, EmailMessage(
            subject=(
                f"ESTUGUIA · Nuevo mensaje sobre {lead.carrera.nombre}"
            ),
            body=render_to_string(
                "interacciones/correos/mensaje_estudiante.txt",
                {
                    "lead": lead,
                    "mensaje": mensaje,
                    "enlace": enlace_instituto(lead),
                },
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[convenio.email_contacto],
        ))
    except Exception:
        logger.exception("No se pudo avisar el mensaje del lead %s",
                         lead.pk)
