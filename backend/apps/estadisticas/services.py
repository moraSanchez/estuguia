"""Registro de eventos de uso (RF13, Sección 3.3).

Reglas:
- Una vista por visitante y día (restricción única en la base): recargar
  la ficha no infla los indicadores.
- No se cuentan bots ni pedidos automáticos (User-Agent, prefetch). Solo
  suman los visitantes sin sesión y las cuentas de estudiante: no el
  equipo (staff, superusuario, administradora) ni las cuentas de los
  institutos, tampoco en su propio instituto. Vale para la web y la API.
- El visitante se guarda como un HMAC: para quien tiene sesión, de su id;
  para quien no, de IP + navegador + día. No se guarda la IP y la huella
  anónima cambia cada día, así que no permite seguir a nadie.
"""
import hashlib
import hmac
import re

from django.conf import settings
from django.db import connection
from django.db.models.constants import OnConflict
from django.db.models.sql import InsertQuery
from django.utils import timezone

from .models import EventoUso

Tipo = EventoUso.Tipo

PATRON_BOT = re.compile(
    r"bot\b|bot/|crawl|spider|slurp|curl|wget|python-requests|httpx|"
    r"aiohttp|scrapy|headless|lighthouse|facebookexternalhit|preview|"
    r"monitor|uptime|java/|go-http-client|okhttp|postman|insomnia",
    re.IGNORECASE,
)
# Únicos roles con sesión que suman en las estadísticas.
ROLES_CON_CONTEO = ("estudiante",)


def es_automatizado(request):
    """Pedido de un bot, de una herramienta o de una precarga."""
    agente = request.META.get("HTTP_USER_AGENT", "").strip()
    if not agente or PATRON_BOT.search(agente):
        return True
    proposito = (
        request.META.get("HTTP_SEC_PURPOSE", "")
        or request.META.get("HTTP_PURPOSE", "")
    ).lower()
    return "prefetch" in proposito


def _es_interno(usuario):
    """Cuenta con sesión que no suma: todo lo que no sea un estudiante.

    Equipo de ESTUGUIA (staff, superusuario o administradora), cuentas de
    los institutos y cualquier rol nuevo que se agregue. Sin sesión, no
    es interno.
    """
    if usuario is None or not usuario.is_authenticated:
        return False
    return (
        usuario.is_staff
        or usuario.is_superuser
        or getattr(usuario, "rol", None) not in ROLES_CON_CONTEO
    )


def debe_contarse(request):
    if request.method != "GET":  # HEAD, precargas de herramientas
        return False
    return not es_automatizado(request) and not _es_interno(
        getattr(request, "user", None)
    )


def ip_cliente(request):
    """IP del visitante. Detrás del proxy de Render se toma la que agregó
    el proxy (``ESTADISTICAS_PROXIES_CONFIABLES``), no la que manda el
    cliente."""
    confiables = getattr(settings, "ESTADISTICAS_PROXIES_CONFIABLES", 0)
    reenviadas = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if confiables and reenviadas:
        partes = [p.strip() for p in reenviadas.split(",") if p.strip()]
        if partes:
            return partes[max(len(partes) - confiables, 0)]
    return request.META.get("REMOTE_ADDR", "")


def _hmac(texto):
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        texto.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def huella_usuario(usuario):
    return _hmac(f"usuario:{usuario.pk}")


def huella_visitante(request, dia):
    usuario = getattr(request, "user", None)
    if usuario is not None and usuario.is_authenticated:
        return huella_usuario(usuario)
    return huella_anonima(request, dia)


def huella_anonima(request, dia):
    """Huella del día sin vínculo con la cuenta (IP + navegador + día)."""
    agente = request.META.get("HTTP_USER_AGENT", "")
    return _hmac(f"anonimo:{dia.isoformat()}:{ip_cliente(request)}:{agente}")


def _guardar_si_no_existe(evento):
    """Inserta el evento salvo que ya exista el del mismo día.

    Devuelve True si se guardó. Lo decide la restricción única de la
    base, en un solo viaje: ``bulk_create(ignore_conflicts=True)`` haría
    tres (BEGIN, INSERT y COMMIT) y no dice si la fila ya estaba.
    """
    consulta = InsertQuery(EventoUso, on_conflict=OnConflict.IGNORE)
    consulta.insert_values(
        [campo for campo in EventoUso._meta.concrete_fields
         if not campo.primary_key],
        [evento],
    )
    (sql, parametros), = consulta.get_compiler(
        connection=connection
    ).as_sql()
    with connection.cursor() as cursor:
        cursor.execute(sql, parametros)
        return cursor.rowcount == 1


def registrar_vista(request, *, carrera=None, instituto=None):
    """Registra la vista de la ficha de una carrera o de un instituto.

    Devuelve True si se contó (primera vista del día de ese visitante).
    """
    if carrera is None and instituto is None:
        raise ValueError("Indicá la carrera o el instituto.")
    if not debe_contarse(request):
        return False
    ahora = timezone.now()
    dia = timezone.localdate(ahora)
    usuario = request.user if request.user.is_authenticated else None
    evento = EventoUso(
        tipo=Tipo.VISTA_CARRERA if carrera else Tipo.VISTA_INSTITUTO,
        carrera=carrera,
        instituto_id=carrera.instituto_id if carrera else instituto.pk,
        usuario=usuario,
        fecha=ahora,
        dia=dia,
        visitante=huella_visitante(request, dia),
    )
    return _guardar_si_no_existe(evento)


def registrar_interaccion(usuario, carrera, tipo):
    """Favorito o solicitud de información de un usuario registrado."""
    if tipo not in (Tipo.FAVORITO, Tipo.SOLICITUD_INFORMACION):
        raise ValueError(f"Tipo de interacción no válido: {tipo}")
    if _es_interno(usuario):
        return False
    ahora = timezone.now()
    evento = EventoUso(
        tipo=tipo,
        carrera=carrera,
        instituto_id=carrera.instituto_id,
        usuario=usuario,
        fecha=ahora,
        dia=timezone.localdate(ahora),
        visitante=huella_usuario(usuario),
    )
    if tipo == Tipo.FAVORITO:
        # Guardar, quitar y volver a guardar en el día cuenta una vez.
        return _guardar_si_no_existe(evento)
    evento.save()
    return True


# Parámetros de /buscar/ que no son un criterio de búsqueda.
PARAMETROS_SIN_CRITERIO = ("page", "orden")


def es_busqueda(parametros):
    """El pedido trae texto o algún filtro (no solo el listado)."""
    return any(
        valor.strip()
        for nombre in parametros
        if nombre not in PARAMETROS_SIN_CRITERIO
        for valor in parametros.getlist(nombre)
    )


def registrar_busqueda(request):
    """CU03 (postcondición): evento de búsqueda anónimo.

    Se cuenta cada búsqueda con texto o filtros, en su primera página
    (pasar de página o cambiar el orden no es una búsqueda nueva). No se
    guarda el texto buscado ni el usuario: el evento es anónimo aunque
    haya sesión. Devuelve True si se registró.
    """
    parametros = request.GET
    if parametros.get("page", "1") not in ("", "1"):
        return False
    if not es_busqueda(parametros) or not debe_contarse(request):
        return False
    ahora = timezone.now()
    dia = timezone.localdate(ahora)
    EventoUso.objects.create(
        tipo=Tipo.BUSQUEDA,
        fecha=ahora,
        dia=dia,
        visitante=huella_anonima(request, dia),
    )
    return True
