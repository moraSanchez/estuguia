"""Auditoría de las solicitudes de información (leads) para el equipo.

La usan el Django Admin y el panel de la app. Solo metadatos: nunca el
texto de los mensajes. Si la persona revocó su consentimiento, tampoco
su nombre ni su correo (Ley 25.326).
"""
from datetime import timedelta

from django.core.paginator import Paginator
from django.db.models import Count, Max, Min, Q
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Lead, MensajeLead

LEADS_POR_PAGINA = 25

# Órdenes de la lista en la app: clave → (etiqueta, campos).
ORDENES_LEADS = {
    "recientes": ("Más recientes", ("-consentimiento_en", "-pk")),
    "antiguas": ("Más antiguas", ("consentimiento_en", "pk")),
    "actividad": ("Última actividad", ("-ultima_actividad", "-pk")),
    "mensajes": ("Más mensajes", ("-cantidad_mensajes", "-pk")),
}
ORDEN_LEADS_INICIAL = "recientes"


def puede_ver_leads(usuario):
    """Tiene permiso para ver los leads, como en el Django Admin.

    Son datos personales: no alcanza con ser parte del equipo.
    """
    return usuario.has_perm("interacciones.view_lead") or usuario.has_perm(
        "interacciones.change_lead"
    )


def leads_con_actividad(queryset=None):
    """Leads con la cantidad de mensajes y las fechas de la lista."""
    if queryset is None:
        queryset = Lead.objects.all()
    return queryset.annotate(
        cantidad_mensajes=Count("mensajes"),
        ultima_actividad=Coalesce(
            Max("mensajes__creado_en"), "consentimiento_en"
        ),
        primera_respuesta_en=Min(
            "mensajes__creado_en",
            filter=Q(
                mensajes__remitente_tipo=MensajeLead.Remitente.INSTITUTO
            ),
        ),
    )


def pagina_leads(*, estado="", texto="", orden="", pagina=None):
    """Lista de leads para la app, de a 25.

    Busca cada palabra en la carrera, el instituto o el correo, como el
    admin. Los leads revocados no se encuentran por correo: ese dato ya
    no se muestra. Un estado desconocido los trae todos.
    """
    if estado not in Lead.Estado.values:
        estado = ""
    if orden not in ORDENES_LEADS:
        orden = ORDEN_LEADS_INICIAL
    leads = Lead.objects.select_related("usuario", "carrera__instituto")
    if estado:
        leads = leads.filter(estado=estado)
    for palabra in (texto or "").split():
        leads = leads.filter(
            Q(carrera__nombre__icontains=palabra)
            | Q(carrera__instituto__nombre__icontains=palabra)
            | Q(usuario__email__icontains=palabra, revocado_en__isnull=True)
        )
    _, campos = ORDENES_LEADS[orden]
    return {
        "estado": estado,
        "estados": [("", "Todas"), *Lead.Estado.choices],
        "orden": orden,
        "ordenes": [
            (clave, etiqueta)
            for clave, (etiqueta, _) in ORDENES_LEADS.items()
        ],
        "pagina": Paginator(
            leads_con_actividad(leads).order_by(*campos), LEADS_POR_PAGINA
        ).get_page(pagina),
    }


# Esperan la primera respuesta del instituto.
ESTADOS_SIN_RESPUESTA = (Lead.Estado.ENVIADO, Lead.Estado.VISTO)
# No llegaron al instituto: hay que reenviarlas.
ESTADOS_SIN_ENVIAR = (Lead.Estado.PENDIENTE, Lead.Estado.ERROR_ENVIO)
INSTITUTOS_EN_RESUMEN = 10


def resumen_leads(dias=30):
    """Totales para las tarjetas del panel del equipo."""
    leads = Lead.objects.order_by()
    por_estado = dict(
        leads.values_list("estado").annotate(cantidad=Count("pk"))
    )
    desde = timezone.now() - timedelta(days=dias)
    return {
        "total": sum(por_estado.values()),
        "recientes": leads.filter(consentimiento_en__gte=desde).count(),
        "dias": dias,
        "sin_respuesta": sum(
            por_estado.get(e, 0) for e in ESTADOS_SIN_RESPUESTA
        ),
        "en_conversacion": por_estado.get(Lead.Estado.EN_CONVERSACION, 0),
        "sin_enviar": sum(por_estado.get(e, 0) for e in ESTADOS_SIN_ENVIAR),
        "por_estado": por_estado,
        "institutos": leads.values("carrera__instituto").distinct().count(),
    }


def leads_por_instituto(limite=INSTITUTOS_EN_RESUMEN):
    """Institutos con más solicitudes y en qué punto están."""
    return list(
        Lead.objects.order_by()
        .values("carrera__instituto__pk", "carrera__instituto__nombre")
        .annotate(
            total=Count("pk"),
            sin_respuesta=Count(
                "pk", filter=Q(estado__in=ESTADOS_SIN_RESPUESTA)
            ),
            en_conversacion=Count(
                "pk", filter=Q(estado=Lead.Estado.EN_CONVERSACION)
            ),
            sin_enviar=Count("pk", filter=Q(estado__in=ESTADOS_SIN_ENVIAR)),
        )
        .order_by("-total", "carrera__instituto__nombre")[:limite]
    )


def lead_para_auditar(pk):
    """El lead con su persona, carrera e instituto, o ``None``."""
    return (
        Lead.objects.select_related("usuario", "carrera__instituto")
        .filter(pk=pk).first()
    )


ACTOR_ESTUDIANTE = "estudiante"
ACTOR_INSTITUTO = "instituto"
ACTOR_SISTEMA = "sistema"


def _evento(fecha, actor, accion, detalles=(), tipo="neutro"):
    return {
        "fecha": fecha,
        "actor": actor,
        "accion": accion,
        "detalles": list(detalles),
        "tipo": tipo,
    }


def _lectura(mensaje):
    if mensaje.leido_en:
        leido = timezone.localtime(mensaje.leido_en)
        return f"Leído el {leido:%d/%m/%Y %H:%M}"
    return "No leído"


def historial_actividad(lead, mensajes):
    """Línea de tiempo del lead con metadatos, sin el texto de los mensajes.

    Minimización de datos (Ley 25.326): el equipo audita que hubo
    contacto, quién lo hizo, cuándo y si se leyó, pero no lee la
    conversación privada entre la persona y el instituto.
    """
    eventos = [_evento(
        lead.consentimiento_en, ACTOR_ESTUDIANTE,
        "Solicitud de información con consentimiento",
        ["Autorizó compartir nombre y correo"], "ok",
    )]
    respuestas_instituto = 0
    for indice, mensaje in enumerate(mensajes):
        largo = f"{len(mensaje.cuerpo)} caracteres"
        if mensaje.remitente_tipo == MensajeLead.Remitente.ESTUDIANTE:
            accion = (
                "Consulta inicial enviada" if indice == 0
                else "Réplica enviada por el estudiante"
            )
            actor = ACTOR_ESTUDIANTE
        else:
            respuestas_instituto += 1
            accion = (
                "Respuesta enviada por el instituto"
                if respuestas_instituto == 1
                else "Nueva respuesta del instituto"
            )
            actor = ACTOR_INSTITUTO
        eventos.append(_evento(
            mensaje.creado_en, actor, accion, [largo, _lectura(mensaje)],
            "mensaje",
        ))
    if lead.visto_en:
        eventos.append(_evento(
            lead.visto_en, ACTOR_INSTITUTO,
            "Consulta vista por el instituto", ["Primera apertura"], "ok",
        ))
    if lead.cerrado_en:
        eventos.append(_evento(
            lead.cerrado_en, ACTOR_ESTUDIANTE, "Consulta cerrada",
            ["No admite mensajes nuevos"], "neutro",
        ))
    if lead.revocado_en:
        eventos.append(_evento(
            lead.revocado_en, ACTOR_ESTUDIANTE, "Consentimiento revocado",
            ["Ley 25.326: datos personales ocultos y conversación bloqueada"],
            "alerta",
        ))
    # Mismo instante: el orden en que se agregaron (estable).
    return sorted(eventos, key=lambda e: e["fecha"])


def resumen_auditoria(lead):
    """Datos del detalle de un lead para el equipo (admin y app).

    No incluye el texto de los mensajes: solo metadatos.
    """
    mensajes = list(lead.mensajes.order_by("creado_en", "pk"))
    primera = next(
        (
            m for m in mensajes
            if m.remitente_tipo == MensajeLead.Remitente.INSTITUTO
        ),
        None,
    )
    ahora = timezone.now()
    revocado = lead.revocado_en is not None
    return {
        "lead": lead,
        "eventos": historial_actividad(lead, mensajes),
        "cantidad_mensajes": len(mensajes),
        "cantidad_estudiante": sum(
            m.remitente_tipo == MensajeLead.Remitente.ESTUDIANTE
            for m in mensajes
        ),
        "cantidad_instituto": sum(
            m.remitente_tipo == MensajeLead.Remitente.INSTITUTO
            for m in mensajes
        ),
        "primera_respuesta": (
            duracion(primera.creado_en - lead.consentimiento_en)
            if primera else None
        ),
        "primera_respuesta_en": primera.creado_en if primera else None,
        "token_vencido": (
            lead.token_vence_en is not None and lead.token_vence_en <= ahora
        ),
        # Revocado: no se muestran nombre ni correo de la persona.
        "anonimo": revocado,
    }


def duracion(delta):
    """«3 h 20 min», «2 d 4 h»: legible en el listado."""
    minutos = int(delta.total_seconds() // 60)
    dias, minutos = divmod(minutos, 60 * 24)
    horas, minutos = divmod(minutos, 60)
    if dias:
        return f"{dias} d {horas} h"
    if horas:
        return f"{horas} h {minutos} min"
    return f"{minutos} min"
