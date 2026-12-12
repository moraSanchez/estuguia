"""Plan y suscripción del instituto, con pago por Mercado Pago.

- /panel/instituto/planes/: plan actual, comparativa de los tres planes e
  historial de pagos. Solo el lector institucional de su instituto.
- /panel/instituto/planes/<plan>/: confirmación previa. Al confirmar un
  plan pago se crea la preferencia de Checkout Pro y se va a Mercado
  Pago; el Plan Básico se aplica sin pago.
- /panel/instituto/planes/retorno/<resultado>/: vuelta desde Mercado
  Pago. El estado se consulta a la API por ``payment_id``; los parámetros
  de la URL nunca activan un plan por sí solos. Con un sitio local
  Mercado Pago no vuelve: al abrir los planes se buscan los pagos de los
  intentos pendientes.
- /panel/instituto/planes/cancelar/ y /mantener/: cancelación programada
  del plan pago (sigue hasta su vencimiento) y su anulación.
- /panel/instituto/planes/pagos/<id>/: comprobante de un pago aprobado.
- /pagos/mercadopago/webhook/: notificaciones de Mercado Pago (POST,
  sin CSRF ni sesión, con firma si hay ``MERCADOPAGO_WEBHOOK_SECRET``).

La lógica vive en ``apps.suscripciones.services``.
"""
import json
import logging
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from apps.suscripciones import mercadopago, planes, services
from apps.suscripciones.models import PagoSuscripcion

from .views_institucional import (
    _sin_acceso_institucional,
    instituto_del_lector,
)

logger = logging.getLogger(__name__)

RESULTADOS_RETORNO = ("success", "failure", "pending")
SIN_CONVENIO = (
    "Tu instituto no tiene un convenio vigente. Escribinos para "
    "activarlo y poder elegir un plan."
)


def _cuenta_instituto(vista):
    """Lector institucional con acceso activo; pasa el instituto."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        respuesta = _sin_acceso_institucional(request)
        if respuesta is not None:
            return respuesta
        instituto = instituto_del_lector(request.user)
        return vista(request, instituto, *args, **kwargs)

    return envoltura


def _convenio(request, instituto):
    convenio = services.convenio_del_instituto(instituto, request.user)
    return services.actualizar_vencimiento(convenio)


def _es_plan_actual(convenio, plan):
    return (
        convenio is not None
        and convenio.plan == plan.codigo
        and convenio.plan_vigente()
    )


@require_safe
@_cuenta_instituto
def planes_instituto(request, instituto):
    # Respaldo del retorno y del webhook (en desarrollo no llegan).
    for pago in services.sincronizar_pendientes(instituto):
        _avisar_estado(request, pago)
    convenio = _convenio(request, instituto)
    plan_actual = planes.obtener(convenio.plan) if convenio else None
    tarjetas = [
        {"plan": plan, "actual": _es_plan_actual(convenio, plan)}
        for plan in planes.todos()
    ]
    pagos = services.historial_visible(instituto)
    return render(request, "web/panel_instituto_planes.html", {
        "instituto": instituto,
        "convenio": convenio,
        "plan_actual": plan_actual,
        "tarjetas": tarjetas,
        "pagos": pagos,
        "pago_pendiente": pagos.filter(
            estado=PagoSuscripcion.Estado.PENDING
        ).exclude(payment_id="").first(),
        "mp_configurado": mercadopago.configurado(),
        "mostrar_ayuda_configuracion": settings.DEBUG,
        "dias": settings.SUSCRIPCION_DIAS,
    })


def _back_urls(request):
    """URLs de vuelta: con SITIO_URL si es pública, si no las del pedido.

    Mercado Pago no acepta las locales (``datos_preferencia`` las omite).
    """
    rutas = {
        resultado: reverse(
            "web:panel_instituto_planes_retorno", args=[resultado]
        )
        for resultado in RESULTADOS_RETORNO
    }
    if services.url_publica(settings.SITIO_URL):
        return {r: settings.SITIO_URL + ruta for r, ruta in rutas.items()}
    return {r: request.build_absolute_uri(ruta) for r, ruta in rutas.items()}


@require_http_methods(["GET", "POST"])
@_cuenta_instituto
def confirmar_plan(request, instituto, codigo):
    plan = planes.obtener(codigo)
    if plan is None:
        raise Http404("Ese plan no existe.")
    volver = redirect("web:panel_instituto_planes")
    convenio = _convenio(request, instituto)
    if convenio is None:
        messages.error(request, SIN_CONVENIO)
        return volver
    # Un plan pago vigente se puede renovar antes de que venza (el
    # período nuevo se suma); el Básico vigente no tiene nada que hacer.
    if _es_plan_actual(convenio, plan) and plan.gratuito:
        messages.info(request, f"El Plan {plan.nombre} ya es tu plan actual.")
        return volver

    if request.method == "POST":
        if plan.gratuito:
            try:
                services.cambiar_a_basico(convenio)
            except services.CambioNoPermitido as error:
                messages.info(request, str(error))
                return volver
            messages.success(
                request, "Listo: tu instituto pasó al Plan Básico."
            )
            return volver
        if not mercadopago.configurado():
            messages.warning(
                request,
                "Los pagos con Mercado Pago todavía no están habilitados. "
                "Probá más tarde o escribinos.",
            )
            return volver
        try:
            _pago, url = services.iniciar_pago(
                convenio, plan.codigo, request.user, _back_urls(request)
            )
        except mercadopago.ErrorMercadoPago:
            messages.error(
                request,
                "No pudimos conectar con Mercado Pago. No se hizo ningún "
                "cobro: probá de nuevo en unos minutos.",
            )
            return volver
        return redirect(url)

    return render(request, "web/panel_instituto_plan_confirmar.html", {
        "renovacion": _es_plan_actual(convenio, plan),
        "instituto": instituto,
        "convenio": convenio,
        "plan": plan,
        "plan_actual": planes.obtener(convenio.plan),
        "mp_configurado": mercadopago.configurado(),
        "mostrar_ayuda_configuracion": settings.DEBUG,
        "dias": settings.SUSCRIPCION_DIAS,
    })


@require_POST
@_cuenta_instituto
def cancelar_plan(request, instituto):
    """Cancelación programada: el plan sigue hasta su vencimiento."""
    convenio = _convenio(request, instituto)
    if convenio is None:
        messages.error(request, SIN_CONVENIO)
    else:
        try:
            convenio = services.programar_cancelacion(convenio)
        except services.CambioNoPermitido as error:
            messages.info(request, str(error))
        else:
            messages.success(
                request,
                f"Listo: tu Plan {convenio.get_plan_display()} sigue hasta "
                f"el {convenio.suscripcion_vence:%d/%m/%Y} y después pasa "
                "al Plan Básico.",
            )
    return redirect("web:panel_instituto_planes")


@require_POST
@_cuenta_instituto
def mantener_plan(request, instituto):
    """Deshace la cancelación programada antes del vencimiento."""
    convenio = _convenio(request, instituto)
    if convenio is None:
        messages.error(request, SIN_CONVENIO)
    else:
        try:
            convenio = services.deshacer_cancelacion(convenio)
        except services.CambioNoPermitido as error:
            messages.info(request, str(error))
        else:
            messages.success(
                request,
                f"Perfecto: mantenés el Plan {convenio.get_plan_display()}.",
            )
    return redirect("web:panel_instituto_planes")


@require_safe
@_cuenta_instituto
def comprobante_pago(request, instituto, pk):
    """Detalle de un pago aprobado del instituto (para imprimir)."""
    pago = get_object_or_404(
        PagoSuscripcion.objects.select_related("convenio__instituto"),
        pk=pk, convenio__instituto=instituto,
        estado=PagoSuscripcion.Estado.APPROVED,
    )
    datos_mp = pago.metadatos.get("pago_mp", {})
    return render(request, "web/panel_instituto_comprobante.html", {
        "instituto": instituto,
        "pago": pago,
        "medio_pago": MEDIOS_PAGO.get(
            datos_mp.get("payment_type_id"), ""
        ),
    })


MEDIOS_PAGO = {
    "credit_card": "Tarjeta de crédito",
    "debit_card": "Tarjeta de débito",
    "prepaid_card": "Tarjeta prepaga",
    "account_money": "Dinero en cuenta de Mercado Pago",
    "ticket": "Pago en efectivo",
    "bank_transfer": "Transferencia",
}


MENSAJES_ESTADO = {
    PagoSuscripcion.Estado.APPROVED: (
        messages.SUCCESS,
        "¡Pago aprobado! Tu Plan {plan} está activo hasta el {hasta}.",
    ),
    PagoSuscripcion.Estado.PENDING: (
        messages.INFO,
        "Tu pago del Plan {plan} está pendiente de acreditación. Te "
        "avisamos acá cuando Mercado Pago lo confirme.",
    ),
    PagoSuscripcion.Estado.REJECTED: (
        messages.ERROR,
        "Mercado Pago rechazó el pago del Plan {plan}. No se hizo ningún "
        "cobro: podés reintentar con otro medio de pago.",
    ),
    PagoSuscripcion.Estado.CANCELLED: (
        messages.WARNING,
        "El pago del Plan {plan} no se completó. Podés reintentarlo "
        "cuando quieras.",
    ),
}


def _avisar_estado(request, pago):
    nivel, texto = MENSAJES_ESTADO[pago.estado]
    hasta = (
        f"{pago.periodo_hasta:%d/%m/%Y}" if pago.periodo_hasta else ""
    )
    messages.add_message(
        request, nivel,
        texto.format(plan=pago.get_plan_display(), hasta=hasta),
    )


@require_safe
@_cuenta_instituto
def retorno_pago(request, instituto, resultado):
    if resultado not in RESULTADOS_RETORNO:
        raise Http404
    volver = redirect("web:panel_instituto_planes")
    referencia = request.GET.get("external_reference", "")
    pago = PagoSuscripcion.objects.filter(
        external_reference=referencia, convenio__instituto=instituto
    ).first()
    if pago is None:
        messages.error(
            request, "No encontramos ese pago en los de tu instituto."
        )
        return volver

    payment_id = (
        request.GET.get("payment_id") or request.GET.get("collection_id")
        or ""
    ).strip()
    if payment_id and payment_id.isdigit():
        try:
            actualizado = services.procesar_pago(
                payment_id, "retorno", pago_esperado=pago
            )
        except mercadopago.ErrorMercadoPago:
            messages.warning(
                request,
                "Volviste de Mercado Pago, pero no pudimos confirmar el "
                "estado del pago. Lo verificamos de nuevo en unos minutos.",
            )
            return volver
        if actualizado is None:
            messages.error(
                request, "Ese pago de Mercado Pago no corresponde a este plan."
            )
            return volver
        _avisar_estado(request, actualizado)
        return volver

    # Sin pago: volvió sin pagar o canceló en Mercado Pago.
    if resultado == "failure":
        pago = services.cancelar_sin_pago(pago)
    _avisar_estado(request, pago)
    return volver


def _datos_notificacion(request):
    """Tipo y id de la notificación (query string o cuerpo JSON)."""
    try:
        cuerpo = json.loads(request.body or b"{}")
    except ValueError:
        cuerpo = {}
    if not isinstance(cuerpo, dict):
        cuerpo = {}
    datos = cuerpo.get("data") if isinstance(cuerpo.get("data"), dict) else {}
    tipo = (
        request.GET.get("type") or request.GET.get("topic")
        or cuerpo.get("type") or cuerpo.get("topic") or ""
    )
    data_id = (
        request.GET.get("data.id") or request.GET.get("id")
        or datos.get("id") or ""
    )
    return str(tipo), str(data_id)


@csrf_exempt
@require_POST
def webhook_mercadopago(request):
    tipo, data_id = _datos_notificacion(request)
    if settings.MERCADOPAGO_WEBHOOK_SECRET and not mercadopago.firma_valida(
        request.headers.get("x-signature", ""),
        request.headers.get("x-request-id", ""),
        request.GET.get("data.id") or data_id,
    ):
        return HttpResponse("Firma inválida.", status=401)
    if tipo != "payment" or not data_id.isdigit():
        # Otros avisos (merchant_order, pruebas): nada que hacer.
        return HttpResponse(status=200)
    if not mercadopago.configurado():
        return HttpResponse("Mercado Pago no configurado.", status=503)
    try:
        services.procesar_pago(data_id, "webhook")
    except mercadopago.ErrorMercadoPago:
        # Mercado Pago reintenta las notificaciones que no reciben 2xx.
        logger.warning("No se pudo verificar el pago %s del webhook.",
                       data_id)
        return HttpResponse("Reintentar.", status=502)
    return HttpResponse(status=200)
