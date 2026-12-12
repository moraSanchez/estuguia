# 06 — Suscripción institucional con Mercado Pago

Propuesta, Sección 2.5 (fuentes de ingreso, Fase 2) y Sección 7 (Mercado
Pago). Extiende el DER.

## Modelo

- `CONVENIO` suma `plan` (`basico`, `pro`, `destacado`),
  `estado_suscripcion` (`activa`, `pendiente_pago`, `vencida`,
  `cancelada`), `suscripcion_inicio` y `suscripcion_vence`. Los convenios
  existentes (los cuatro pilotos incluidos) quedan en Básico, activos y
  sin vencimiento.
- `PAGO_SUSCRIPCION` (app `suscripciones`) guarda cada intento de pago:
  plan, monto, moneda (`ARS`), estado (`pending`, `approved`,
  `rejected`, `cancelled`), estado y detalle crudos de Mercado Pago,
  `external_reference` (UUID propio), `preference_id`, `payment_id`, el
  período que habilitó y metadatos de auditoría **sin datos del
  pagador**.
- Los planes (nombre, beneficios) están en código
  (`apps/suscripciones/planes.py`); los precios, en la configuración
  (`SUSCRIPCION_PRECIO_PRO_ARS`, `SUSCRIPCION_PRECIO_DESTACADO_ARS`),
  porque la propuesta los define a partir de los pilotos.

## Flujo

1. El lector institucional elige un plan en `/panel/instituto/planes/` y
   confirma. El Plan Básico se aplica en el momento, sin pago.
2. Para un plan pago se crea el registro `pending` y una preferencia de
   Checkout Pro (`/checkout/preferences`) con `external_reference`,
   `back_urls` a `/panel/instituto/planes/retorno/<resultado>/` y, con
   dominio https, `notification_url` y `auto_return`.
3. El plan se activa solo cuando `GET /v1/payments/{id}` devuelve
   `approved` con la misma referencia, el mismo monto y en ARS, ya sea
   desde el retorno o desde el webhook (`/pagos/mercadopago/webhook/`,
   con firma `x-signature` si hay `MERCADOPAGO_WEBHOOK_SECRET`). Los
   parámetros de la URL de retorno nunca alcanzan.
4. Cada pago aprobado habilita `SUSCRIPCION_DIAS` (30) días; renovar el
   mismo plan suma el período. No hay débito automático (Checkout Pro es
   un pago único). Una devolución o contracargo cancela el período.
5. Los cambios del convenio quedan en `AUDITORIA` sin administradora (los
   hizo el sistema).

## Fuera de alcance por ahora

- El plan todavía no restringe funciones: los pilotos siguen con el panel
  completo y la exportación CSV.
- El espacio patrocinado del Plan Destacado y los informes periódicos se
  muestran como «próximamente». Cuando existan, el contenido patrocinado
  va siempre etiquetado y no cambia el orden de la búsqueda ni el test.
