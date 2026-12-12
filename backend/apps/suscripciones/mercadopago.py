"""Cliente mínimo de la API REST de Mercado Pago (Checkout Pro).

Usa ``requests`` (ya es dependencia del proyecto) en lugar del SDK:
solo hacen falta dos llamadas, crear la preferencia y consultar un pago.

- Preferencias: POST /checkout/preferences
- Pagos: GET /v1/payments/{id} y GET /v1/payments/search
- Firma de los webhooks: cabecera ``x-signature`` (HMAC-SHA256 del
  manifiesto ``id:<data.id>;request-id:<x-request-id>;ts:<ts>;``).
"""
import hashlib
import hmac
import logging

import requests

from django.conf import settings

logger = logging.getLogger(__name__)

API_URL = "https://api.mercadopago.com"


class ErrorMercadoPago(Exception):
    """La API no respondió o respondió con un error."""


class MercadoPagoNoConfigurado(ErrorMercadoPago):
    """Falta ``MERCADOPAGO_ACCESS_TOKEN``."""


def configurado():
    return bool(settings.MERCADOPAGO_ACCESS_TOKEN)


def modo_sandbox():
    valor = str(settings.MERCADOPAGO_SANDBOX).strip().lower()
    if valor in ("1", "true", "si", "sí", "yes"):
        return True
    if valor in ("0", "false", "no"):
        return False
    return settings.MERCADOPAGO_ACCESS_TOKEN.startswith("TEST-")


def _cabeceras(idempotencia=None):
    if not configurado():
        raise MercadoPagoNoConfigurado(
            "Falta MERCADOPAGO_ACCESS_TOKEN en backend/.env."
        )
    cabeceras = {
        "Authorization": f"Bearer {settings.MERCADOPAGO_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    if idempotencia:
        cabeceras["X-Idempotency-Key"] = idempotencia
    return cabeceras


def _respuesta(llamada, descripcion):
    try:
        respuesta = llamada()
    except requests.RequestException as error:
        logger.warning("Mercado Pago no respondió (%s): %s", descripcion,
                       error)
        raise ErrorMercadoPago("Mercado Pago no respondió.") from error
    if respuesta.status_code >= 400:
        # Sin el cuerpo completo en el log: puede traer datos del pagador.
        logger.warning("Mercado Pago respondió %s (%s)",
                       respuesta.status_code, descripcion)
        raise ErrorMercadoPago(
            f"Mercado Pago respondió con el código {respuesta.status_code}."
        )
    try:
        return respuesta.json()
    except ValueError as error:
        raise ErrorMercadoPago(
            "Respuesta inválida de Mercado Pago."
        ) from error


def crear_preferencia(datos, idempotencia):
    """Crea una preferencia de Checkout Pro y devuelve su JSON."""
    cabeceras = _cabeceras(idempotencia)
    return _respuesta(
        lambda: requests.post(
            f"{API_URL}/checkout/preferences", json=datos,
            headers=cabeceras,
            timeout=settings.MERCADOPAGO_TIMEOUT_SEGUNDOS,
        ),
        "crear preferencia",
    )


def consultar_pago(payment_id):
    """Datos de un pago tal como los tiene Mercado Pago."""
    payment_id = str(payment_id).strip()
    if not payment_id.isdigit():
        raise ErrorMercadoPago("Identificador de pago inválido.")
    cabeceras = _cabeceras()
    return _respuesta(
        lambda: requests.get(
            f"{API_URL}/v1/payments/{payment_id}", headers=cabeceras,
            timeout=settings.MERCADOPAGO_TIMEOUT_SEGUNDOS,
        ),
        "consultar pago",
    )


def buscar_pagos(external_reference):
    """Pagos de una referencia externa, el más reciente primero."""
    cabeceras = _cabeceras()
    datos = _respuesta(
        lambda: requests.get(
            f"{API_URL}/v1/payments/search", headers=cabeceras,
            params={
                "external_reference": external_reference,
                "sort": "date_created", "criteria": "desc",
            },
            timeout=settings.MERCADOPAGO_TIMEOUT_SEGUNDOS,
        ),
        "buscar pagos",
    )
    resultados = datos.get("results") if isinstance(datos, dict) else None
    return resultados if isinstance(resultados, list) else []


def url_de_pago(preferencia):
    """URL de Checkout Pro a la que se manda al instituto."""
    if modo_sandbox() and preferencia.get("sandbox_init_point"):
        return preferencia["sandbox_init_point"]
    return preferencia.get("init_point") or preferencia.get(
        "sandbox_init_point", ""
    )


def firma_valida(x_signature, x_request_id, data_id, secreto=None):
    """Verifica la cabecera ``x-signature`` de una notificación."""
    secreto = secreto if secreto is not None else (
        settings.MERCADOPAGO_WEBHOOK_SECRET
    )
    if not secreto or not x_signature:
        return False
    partes = {}
    for parte in x_signature.split(","):
        clave, _, valor = parte.strip().partition("=")
        partes[clave.strip()] = valor.strip()
    ts, v1 = partes.get("ts"), partes.get("v1")
    if not ts or not v1:
        return False
    data_id = str(data_id or "")
    if data_id.isalnum():
        data_id = data_id.lower()
    manifiesto = ""
    if data_id:
        manifiesto += f"id:{data_id};"
    if x_request_id:
        manifiesto += f"request-id:{x_request_id};"
    manifiesto += f"ts:{ts};"
    esperado = hmac.new(
        secreto.encode(), manifiesto.encode(), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(esperado, v1)
