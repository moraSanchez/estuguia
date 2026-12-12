"""Suscripción institucional: cambio de plan y pagos con Mercado Pago.

Reglas:
- Un plan pago solo se activa con un pago que Mercado Pago informa como
  ``approved`` al consultarlo por su id (nunca con los parámetros de la
  URL de retorno), con la misma referencia, el mismo monto y en ARS.
- Cada pago aprobado habilita ``SUSCRIPCION_DIAS`` días. Si renueva el
  mismo plan antes de que venza, el período se suma al vigente.
- Pasar al Plan Básico no pasa por Mercado Pago y es inmediato. La
  cancelación programada, en cambio, mantiene el plan pago hasta su
  vencimiento y ese día lo pasa al Básico.
- Al vencer sin cancelación, el plan queda «vencida» para renovarlo. El
  vencimiento se aplica al abrir el panel de planes y con el comando
  diario ``vencer_suscripciones``.
- Cada cambio del convenio queda en la auditoría (sin administradora:
  lo hizo el sistema o el instituto).
"""
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from django.conf import settings
from django.db import transaction
from django.db.models import Max, Q
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Convenio
from apps.estadisticas.models import AccesoInstitucional
from apps.trazabilidad.services import instantanea_desde_db, registrar_cambios

from . import mercadopago, planes
from .models import PagoSuscripcion

EstadoSuscripcion = Convenio.EstadoSuscripcion
Estado = PagoSuscripcion.Estado

# Estado de Mercado Pago -> estado del intento de pago.
ESTADOS_MP = {
    "approved": Estado.APPROVED,
    "authorized": Estado.PENDING,
    "pending": Estado.PENDING,
    "in_process": Estado.PENDING,
    "in_mediation": Estado.PENDING,
    "rejected": Estado.REJECTED,
    "cancelled": Estado.CANCELLED,
    "refunded": Estado.CANCELLED,
    "charged_back": Estado.CANCELLED,
}

# Campos del pago de Mercado Pago que se guardan: ninguno identifica al
# pagador.
CAMPOS_AUDITORIA = (
    "id", "status", "status_detail", "transaction_amount", "currency_id",
    "date_created", "date_approved", "payment_method_id", "payment_type_id",
    "external_reference", "live_mode",
)
MAXIMO_EVENTOS = 20
# Horas tras las que un intento sin pago se considera abandonado y deja
# de mostrarse en el historial del panel.
HORAS_INTENTO_ABANDONADO = 2


class CambioNoPermitido(Exception):
    """El cambio de plan no se puede hacer (mensaje para el instituto)."""


# ---------------------------------------------------------------------
# Convenio y estado del plan
# ---------------------------------------------------------------------
def convenio_del_instituto(instituto, usuario=None):
    """Convenio vigente al que se asocia la suscripción, o None.

    Primero el del acceso institucional de la cuenta; si no tiene, el
    convenio vigente más reciente del instituto.
    """
    if usuario is not None:
        acceso = (
            AccesoInstitucional.objects.filter(
                usuario=usuario, instituto=instituto, activo=True,
                convenio__estado=Convenio.Estado.VIGENTE,
            ).select_related("convenio").first()
        )
        if acceso is not None:
            return acceso.convenio
    return (
        Convenio.objects.filter(
            instituto=instituto, estado=Convenio.Estado.VIGENTE
        ).order_by("-fecha_inicio", "-pk").first()
    )


def _guardar_auditado(convenio, anteriores, campos):
    convenio.save(update_fields=[*campos])
    registrar_cambios(convenio, anteriores, admin=None)


def actualizar_vencimiento(convenio, hoy=None):
    """Aplica el fin de un plan pago cuyo período terminó.

    Con cancelación programada pasa al Plan Básico desde el día siguiente
    al vencimiento; sin ella queda vencido, a la espera de una renovación.
    """
    hoy = hoy or timezone.localdate()
    if (
        convenio is None
        or not convenio.plan_pago
        or convenio.estado_suscripcion != EstadoSuscripcion.ACTIVA
        or convenio.suscripcion_vence is None
        or convenio.suscripcion_vence >= hoy
    ):
        return convenio
    anteriores = instantanea_desde_db(convenio)
    if convenio.cancelar_al_vencer:
        convenio.suscripcion_inicio = (
            convenio.suscripcion_vence + timedelta(days=1)
        )
        convenio.plan = planes.Plan.BASICO
        convenio.suscripcion_vence = None
        convenio.cancelar_al_vencer = False
        convenio.cancelacion_solicitada_en = None
        campos = [
            "plan", "suscripcion_inicio", "suscripcion_vence",
            "cancelar_al_vencer", "cancelacion_solicitada_en",
        ]
    else:
        convenio.estado_suscripcion = EstadoSuscripcion.VENCIDA
        campos = ["estado_suscripcion"]
    _guardar_auditado(convenio, anteriores, campos)
    return convenio


def vencer_suscripciones(hoy=None):
    """Aplica todos los vencimientos pendientes. Devuelve cuántos."""
    hoy = hoy or timezone.localdate()
    vencidos = Convenio.objects.filter(
        estado_suscripcion=EstadoSuscripcion.ACTIVA,
        suscripcion_vence__lt=hoy,
    ).exclude(plan=planes.Plan.BASICO)
    cantidad = 0
    for convenio in vencidos:
        with transaction.atomic():
            convenio = Convenio.objects.select_for_update().get(
                pk=convenio.pk
            )
            actualizar_vencimiento(convenio, hoy)
            cantidad += 1
    return cantidad


def programar_cancelacion(convenio):
    """El plan pago sigue hasta su vencimiento y después pasa al Básico."""
    with transaction.atomic():
        convenio = Convenio.objects.select_for_update().get(pk=convenio.pk)
        if not convenio.plan_pago or not convenio.plan_vigente():
            raise CambioNoPermitido(
                "Solo se puede cancelar un plan pago vigente."
            )
        if convenio.cancelar_al_vencer:
            raise CambioNoPermitido(
                "La cancelación ya estaba programada."
            )
        anteriores = instantanea_desde_db(convenio)
        convenio.cancelar_al_vencer = True
        convenio.cancelacion_solicitada_en = timezone.now()
        _guardar_auditado(convenio, anteriores, [
            "cancelar_al_vencer", "cancelacion_solicitada_en",
        ])
    return convenio


def deshacer_cancelacion(convenio):
    """Mantiene el plan: deja sin efecto la cancelación programada."""
    with transaction.atomic():
        convenio = Convenio.objects.select_for_update().get(pk=convenio.pk)
        if not convenio.cancelar_al_vencer or not convenio.plan_vigente():
            raise CambioNoPermitido(
                "No hay una cancelación programada para deshacer."
            )
        anteriores = instantanea_desde_db(convenio)
        convenio.cancelar_al_vencer = False
        convenio.cancelacion_solicitada_en = None
        _guardar_auditado(convenio, anteriores, [
            "cancelar_al_vencer", "cancelacion_solicitada_en",
        ])
    return convenio


def cambiar_a_basico(convenio):
    """Pasa el convenio al Plan Básico, sin pago y en el momento."""
    with transaction.atomic():
        convenio = Convenio.objects.select_for_update().get(pk=convenio.pk)
        if (
            convenio.plan == planes.Plan.BASICO
            and convenio.estado_suscripcion == EstadoSuscripcion.ACTIVA
        ):
            raise CambioNoPermitido("Ya tenés el Plan Básico.")
        anteriores = instantanea_desde_db(convenio)
        convenio.plan = planes.Plan.BASICO
        convenio.estado_suscripcion = EstadoSuscripcion.ACTIVA
        convenio.suscripcion_inicio = timezone.localdate()
        convenio.suscripcion_vence = None
        convenio.cancelar_al_vencer = False
        convenio.cancelacion_solicitada_en = None
        _guardar_auditado(convenio, anteriores, [
            "plan", "estado_suscripcion", "suscripcion_inicio",
            "suscripcion_vence", "cancelar_al_vencer",
            "cancelacion_solicitada_en",
        ])
    return convenio


# ---------------------------------------------------------------------
# Pago con Checkout Pro
# ---------------------------------------------------------------------
# Hosts que Mercado Pago no acepta en back_urls ni notification_url: con
# ellos descarta las URLs y el checkout termina en «Algo anduvo mal».
HOSTS_LOCALES = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "10.0.2.2"}


def url_publica(url):
    """Si la URL es https y no apunta a la propia máquina."""
    partes = urlsplit(url or "")
    host = (partes.hostname or "").lower()
    return (
        partes.scheme == "https"
        and bool(host)
        and host not in HOSTS_LOCALES
        and not host.endswith((".localhost", ".local"))
    )


def _url_notificacion():
    url = settings.MERCADOPAGO_NOTIFICATION_URL or (
        settings.SITIO_URL + reverse("web:mercadopago_webhook")
    )
    return url if url_publica(url) else ""


def datos_preferencia(pago, plan, back_urls):
    """Cuerpo de la preferencia de Checkout Pro para un pago.

    No lleva ``payer``: paga quien inicia sesión en Mercado Pago (en
    pruebas, el comprador de prueba). ``back_urls``, ``auto_return`` y
    ``notification_url`` van solo con URLs https públicas; en desarrollo
    el pago se confirma consultándolo desde el panel
    (``sincronizar_pendientes``).
    """
    datos = {
        "items": [{
            "id": f"estuguia-plan-{plan.codigo}",
            "title": f"ESTUGUIA — Plan {plan.nombre} (mensual)",
            "description": (
                f"Suscripción institucional por {settings.SUSCRIPCION_DIAS}"
                " días"
            ),
            "quantity": 1,
            "currency_id": "ARS",
            "unit_price": float(pago.monto),
        }],
        "external_reference": pago.external_reference,
        "statement_descriptor": "ESTUGUIA",
        "metadata": {"pago_id": pago.pk, "plan": plan.codigo},
    }
    if back_urls and all(url_publica(url) for url in back_urls.values()):
        datos["back_urls"] = back_urls
        datos["auto_return"] = "approved"
    notificacion = _url_notificacion()
    if notificacion:
        datos["notification_url"] = notificacion
    return datos


def iniciar_pago(convenio, codigo_plan, usuario, back_urls):
    """Registra el pago pendiente y crea su preferencia.

    Devuelve ``(pago, url_checkout)``. Si Mercado Pago falla, el pago
    queda cancelado y se propaga ``ErrorMercadoPago``.
    """
    plan = planes.obtener(codigo_plan)
    if plan is None or plan.gratuito:
        raise CambioNoPermitido("Ese plan no se paga con Mercado Pago.")
    if not mercadopago.configurado():
        raise mercadopago.MercadoPagoNoConfigurado(
            "Falta MERCADOPAGO_ACCESS_TOKEN en backend/.env."
        )
    pago = PagoSuscripcion.objects.create(
        convenio=convenio, plan=plan.codigo, monto=plan.precio,
        moneda="ARS", usuario=usuario,
    )
    try:
        preferencia = mercadopago.crear_preferencia(
            datos_preferencia(pago, plan, back_urls),
            idempotencia=pago.external_reference,
        )
        url = mercadopago.url_de_pago(preferencia)
        if not preferencia.get("id") or not url:
            raise mercadopago.ErrorMercadoPago(
                "La preferencia no trae la URL de pago."
            )
    except mercadopago.ErrorMercadoPago as error:
        pago.estado = Estado.CANCELLED
        _anotar_evento(pago, "preferencia", error=str(error))
        pago.save(update_fields=["estado", "metadatos", "actualizado_en"])
        raise
    pago.preference_id = str(preferencia["id"])
    _anotar_evento(pago, "preferencia", preference_id=pago.preference_id)
    pago.save(update_fields=["preference_id", "metadatos", "actualizado_en"])
    return pago, url


def cancelar_sin_pago(pago):
    """Volvió de Mercado Pago sin pagar: el intento queda cancelado.

    Si después llega un pago real de esa preferencia, ``procesar_pago``
    lo aplica igual.
    """
    with transaction.atomic():
        pago = PagoSuscripcion.objects.select_for_update().get(pk=pago.pk)
        if pago.estado == Estado.PENDING and not pago.payment_id:
            pago.estado = Estado.CANCELLED
            _anotar_evento(pago, "retorno", resultado="failure")
            pago.save(
                update_fields=["estado", "metadatos", "actualizado_en"]
            )
    return pago


def _anotar_evento(pago, origen, **datos):
    eventos = pago.metadatos.get("eventos", [])
    eventos.append({
        "origen": origen, "fecha": timezone.now().isoformat(), **datos,
    })
    pago.metadatos["eventos"] = eventos[-MAXIMO_EVENTOS:]


def _monto(valor):
    try:
        return Decimal(str(valor)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError):
        return None


def procesar_pago(payment_id, origen, pago_esperado=None):
    """Consulta un pago en Mercado Pago y aplica su estado.

    ``origen`` es "retorno" o "webhook". Con ``pago_esperado`` (el del
    retorno al panel), el pago de Mercado Pago tiene que ser de ese
    registro. Devuelve el ``PagoSuscripcion`` actualizado, o None si el
    pago no es de ESTUGUIA. Puede lanzar ``ErrorMercadoPago``.
    """
    datos = mercadopago.consultar_pago(payment_id)
    referencia = str(datos.get("external_reference") or "")
    if pago_esperado is not None and (
        referencia != pago_esperado.external_reference
    ):
        return None

    with transaction.atomic():
        pago = (
            PagoSuscripcion.objects.select_for_update()
            .filter(external_reference=referencia).first()
        )
        if pago is None:
            return None
        estado_mp = str(datos.get("status") or "")
        nuevo = ESTADOS_MP.get(estado_mp, Estado.PENDING)
        _anotar_evento(pago, origen, payment_id=str(datos.get("id", "")),
                       status=estado_mp)

        coincide = (
            _monto(datos.get("transaction_amount")) == pago.monto
            and datos.get("currency_id") == pago.moneda
        )
        if nuevo == Estado.APPROVED and not coincide:
            # No se activa nada: el monto o la moneda no son los del plan.
            nuevo = Estado.REJECTED
            _anotar_evento(pago, origen, error="monto o moneda distintos")

        anterior = pago.estado
        pago.payment_id = str(datos.get("id") or payment_id)
        pago.estado_mp = estado_mp[:30]
        pago.detalle_mp = str(datos.get("status_detail") or "")[:80]
        pago.metadatos["pago_mp"] = {
            campo: datos.get(campo) for campo in CAMPOS_AUDITORIA
            if campo in datos
        }
        if anterior == Estado.APPROVED and nuevo == Estado.PENDING:
            nuevo = Estado.APPROVED  # Un aviso viejo no deshace la alta.
        pago.estado = nuevo

        convenio = Convenio.objects.select_for_update().get(
            pk=pago.convenio_id
        )
        if nuevo == Estado.APPROVED and anterior != Estado.APPROVED:
            pago.aprobado_en = timezone.now()
            _activar_plan(convenio, pago)
        elif anterior == Estado.APPROVED and nuevo == Estado.CANCELLED:
            _anular_periodo(convenio, pago)
        elif nuevo == Estado.PENDING:
            _marcar_pendiente(convenio)
        elif nuevo in (Estado.REJECTED, Estado.CANCELLED):
            _quitar_pendiente(convenio)
        pago.save()
    return pago


def _activar_plan(convenio, pago):
    hoy = timezone.localdate()
    anteriores = instantanea_desde_db(convenio)
    desde = hoy
    if (
        convenio.plan == pago.plan
        and convenio.plan_vigente(hoy)
        and convenio.suscripcion_vence
    ):
        desde = convenio.suscripcion_vence + timedelta(days=1)
    else:
        convenio.suscripcion_inicio = hoy
    hasta = desde + timedelta(days=settings.SUSCRIPCION_DIAS - 1)
    convenio.plan = pago.plan
    convenio.estado_suscripcion = EstadoSuscripcion.ACTIVA
    convenio.suscripcion_vence = hasta
    # Pagar de nuevo deja sin efecto una cancelación programada.
    convenio.cancelar_al_vencer = False
    convenio.cancelacion_solicitada_en = None
    pago.periodo_desde, pago.periodo_hasta = desde, hasta
    _guardar_auditado(convenio, anteriores, [
        "plan", "estado_suscripcion", "suscripcion_inicio",
        "suscripcion_vence", "cancelar_al_vencer",
        "cancelacion_solicitada_en",
    ])


def _anular_periodo(convenio, pago):
    """Pago devuelto o contracargado: el período que habilitó se corta."""
    if (
        convenio.plan == pago.plan
        and convenio.suscripcion_vence == pago.periodo_hasta
    ):
        anteriores = instantanea_desde_db(convenio)
        convenio.estado_suscripcion = EstadoSuscripcion.CANCELADA
        _guardar_auditado(convenio, anteriores, ["estado_suscripcion"])


def _marcar_pendiente(convenio):
    # Solo un plan pago que ya no está vigente queda «pendiente de pago»:
    # el Básico y un plan pago en curso siguen activos mientras tanto.
    if not convenio.plan_pago or convenio.plan_vigente():
        return
    if convenio.estado_suscripcion != EstadoSuscripcion.PENDIENTE_PAGO:
        anteriores = instantanea_desde_db(convenio)
        convenio.estado_suscripcion = EstadoSuscripcion.PENDIENTE_PAGO
        _guardar_auditado(convenio, anteriores, ["estado_suscripcion"])


def _quitar_pendiente(convenio):
    if convenio.estado_suscripcion != EstadoSuscripcion.PENDIENTE_PAGO:
        return
    anteriores = instantanea_desde_db(convenio)
    if convenio.plan_pago and (
        convenio.suscripcion_vence is None
        or convenio.suscripcion_vence < timezone.localdate()
    ):
        convenio.estado_suscripcion = EstadoSuscripcion.VENCIDA
    else:
        convenio.estado_suscripcion = EstadoSuscripcion.ACTIVA
    _guardar_auditado(convenio, anteriores, ["estado_suscripcion"])


def sincronizar_pendientes(instituto, limite=5, dias=7):
    """Busca en Mercado Pago los pagos de los intentos pendientes.

    Respaldo del retorno y del webhook, que no llegan en desarrollo ni si
    el instituto cierra la pestaña. Cada pago encontrado se verifica con
    ``procesar_pago``. Devuelve los ``PagoSuscripcion`` que cambiaron de
    estado. Si Mercado Pago no responde, no hace nada.
    """
    if not mercadopago.configurado():
        return []
    pendientes = (
        PagoSuscripcion.objects.filter(
            convenio__instituto=instituto, estado=Estado.PENDING,
            creado_en__gte=timezone.now() - timedelta(days=dias),
        ).exclude(preference_id="").order_by("-creado_en")[:limite]
    )
    cambiados = []
    try:
        for pago in pendientes:
            resultados = mercadopago.buscar_pagos(pago.external_reference)
            if not resultados:
                continue
            elegido = next(
                (r for r in resultados if r.get("status") == "approved"),
                resultados[0],
            )
            actualizado = procesar_pago(
                elegido.get("id"), "consulta", pago_esperado=pago
            )
            if actualizado is not None and actualizado.estado != pago.estado:
                cambiados.append(actualizado)
    except mercadopago.ErrorMercadoPago:
        pass
    return cambiados


def pagos_del_instituto(instituto):
    return (
        PagoSuscripcion.objects.filter(convenio__instituto=instituto)
        .order_by("-creado_en", "-pk")
    )


def historial_visible(instituto, ahora=None):
    """Pagos del historial del panel, sin los intentos abandonados.

    Un intento pendiente sin pago en Mercado Pago se oculta si pasaron
    ``HORAS_INTENTO_ABANDONADO`` o si después hubo un pago aprobado. Sigue
    en la base (el admin lo muestra) y ``sincronizar_pendientes`` lo
    revisa: si aparece su pago, vuelve a verse.
    """
    ahora = ahora or timezone.now()
    pagos = pagos_del_instituto(instituto)
    abandonado = Q(
        creado_en__lt=ahora - timedelta(hours=HORAS_INTENTO_ABANDONADO)
    )
    ultimo_aprobado = (
        pagos.filter(estado=Estado.APPROVED)
        .aggregate(ultimo=Max("creado_en"))["ultimo"]
    )
    if ultimo_aprobado is not None:
        abandonado |= Q(creado_en__lt=ultimo_aprobado)
    return pagos.exclude(
        Q(estado=Estado.PENDING, payment_id="") & abandonado
    )
