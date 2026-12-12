"""Plan y suscripción institucional con Mercado Pago (Checkout Pro).

Las llamadas HTTP a la API de Mercado Pago se simulan: ninguna prueba
sale a internet. Cubre la vista de planes y el aislamiento entre
institutos, la preferencia y la redirección a Checkout Pro, la
confirmación por retorno y por webhook (siempre verificada contra la
API), los pagos pendientes y rechazados, y el admin de solo lectura.
"""
import hashlib
import hmac
import json
from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

import pytest

from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Convenio, Instituto
from apps.cuentas.models import Usuario
from apps.estadisticas.models import AccesoInstitucional
from apps.suscripciones import mercadopago, planes, services
from apps.suscripciones.models import PagoSuscripcion
from apps.trazabilidad.models import Auditoria

pytestmark = pytest.mark.django_db

PLANES = "web:panel_instituto_planes"
CONFIRMAR = "web:panel_instituto_plan_confirmar"
RETORNO = "web:panel_instituto_planes_retorno"
WEBHOOK = "web:mercadopago_webhook"
POST = "apps.suscripciones.mercadopago.requests.post"
GET = "apps.suscripciones.mercadopago.requests.get"
Plan = Convenio.Plan
EstadoSuscripcion = Convenio.EstadoSuscripcion
Estado = PagoSuscripcion.Estado


class Respuesta:
    """Respuesta HTTP simulada de la API de Mercado Pago."""

    def __init__(self, datos, status_code=200):
        self._datos = datos
        self.status_code = status_code

    def json(self):
        return self._datos


def pago_mp(pago, status="approved", monto=None, moneda="ARS", id_=987):
    return Respuesta({
        "id": id_,
        "status": status,
        "status_detail": "accredited" if status == "approved" else status,
        "transaction_amount": float(monto if monto is not None else
                                    pago.monto),
        "currency_id": moneda,
        "external_reference": pago.external_reference,
        "payer": {"email": "pagador@example.com"},
        "live_mode": False,
    })


@pytest.fixture(autouse=True)
def credenciales(settings):
    settings.MERCADOPAGO_ACCESS_TOKEN = "TEST-1234-token"
    settings.MERCADOPAGO_WEBHOOK_SECRET = ""
    settings.MERCADOPAGO_NOTIFICATION_URL = ""
    settings.SITIO_URL = "http://localhost:8000"
    settings.SUSCRIPCION_DIAS = 30
    return settings


@pytest.fixture(autouse=True)
def sin_red():
    """Ninguna prueba sale a internet: sin pagos encontrados por defecto."""
    with mock.patch(GET, return_value=Respuesta({"results": []})) as get:
        yield get


def crear_convenio(instituto):
    return Convenio.objects.create(
        instituto=instituto, tipo=Convenio.Tipo.PILOTO,
        email_contacto=f"admisiones{instituto.pk}@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )


def crear_lector(django_user_model, instituto, email):
    usuario = django_user_model.objects.create_user(
        email=email, password="clave-segura-123", nombre="Difusión",
        rol=Usuario.Rol.LECTOR_INSTITUCIONAL,
    )
    AccesoInstitucional.objects.create(usuario=usuario, instituto=instituto)
    return usuario


@pytest.fixture
def convenio(instituto):
    return crear_convenio(instituto)


@pytest.fixture
def lector(django_user_model, instituto, convenio):
    return crear_lector(
        django_user_model, instituto, "difusion@instituto.example"
    )


@pytest.fixture
def cliente(client, lector):
    client.force_login(lector)
    return client


@pytest.fixture
def otro_instituto(django_user_model):
    instituto = Instituto.objects.create(
        nombre="Otro Instituto", gestion=Instituto.Gestion.PRIVADA
    )
    crear_convenio(instituto)
    crear_lector(django_user_model, instituto, "otro@instituto.example")
    return instituto


def nuevo_pago(convenio, plan=Plan.PRO, monto="60000"):
    return PagoSuscripcion.objects.create(
        convenio=convenio, plan=plan, monto=Decimal(monto),
        preference_id="pref-1",
    )


def con_plan(convenio, plan, vence, estado=EstadoSuscripcion.ACTIVA):
    convenio.plan = plan
    convenio.estado_suscripcion = estado
    convenio.suscripcion_inicio = vence - timedelta(days=29)
    convenio.suscripcion_vence = vence
    convenio.save()
    return convenio


def textos(respuesta):
    return [str(m) for m in respuesta.context["messages"]]


# ---------------------------------------------------------------------
# Acceso, vista de planes y aislamiento
# ---------------------------------------------------------------------
class AccesoTests:
    def test_visitante_va_al_login(self, client):
        respuesta = client.get(reverse(PLANES))
        assert respuesta.status_code == 302
        assert reverse("web:ingresar") in respuesta.url

    def test_estudiante_no_entra(self, client, estudiante):
        client.force_login(estudiante)
        assert client.get(reverse(PLANES)).url == reverse("web:inicio")
        assert client.post(
            reverse(CONFIRMAR, args=["pro"])
        ).url == reverse("web:inicio")

    def test_equipo_va_a_su_panel(self, cliente_admin):
        respuesta = cliente_admin.get(reverse(PLANES))
        assert respuesta.url == reverse("web:panel")

    def test_plan_inexistente(self, cliente):
        assert cliente.get(
            reverse(CONFIRMAR, args=["oro"])
        ).status_code == 404

    def test_enlace_desde_el_panel(self, cliente):
        html = cliente.get(reverse("web:panel_instituto")).content.decode()
        assert reverse(PLANES) in html


class PlanesTests:
    def test_convenio_existente_queda_en_basico(self, convenio):
        convenio.refresh_from_db()
        assert convenio.plan == Plan.BASICO
        assert convenio.estado_suscripcion == EstadoSuscripcion.ACTIVA
        assert convenio.suscripcion_vence is None
        assert convenio.plan_vigente()

    def test_muestra_plan_actual_y_comparativa(self, cliente):
        respuesta = cliente.get(reverse(PLANES))
        assert respuesta.status_code == 200
        html = respuesta.content.decode()
        for nombre in ("Plan Básico", "Plan Pro", "Plan Destacado"):
            assert nombre in html
        assert "$0" in html
        assert "$60.000" in html and "$120.000" in html
        assert "Plan actual" in html
        assert "Suscribirme" in html
        assert "Patrocinado" in html
        actuales = [t["plan"].codigo for t in respuesta.context["tarjetas"]
                    if t["actual"]]
        assert actuales == [Plan.BASICO]

    def test_historial_solo_del_instituto(self, cliente, convenio,
                                          otro_instituto):
        propio = nuevo_pago(convenio)
        ajeno = nuevo_pago(otro_instituto.convenios.get())
        respuesta = cliente.get(reverse(PLANES))
        assert list(respuesta.context["pagos"]) == [propio]
        assert ajeno.external_reference not in respuesta.content.decode()

    def test_oculta_intentos_abandonados(self, cliente, convenio):
        hace = timezone.now() - timedelta(hours=3)
        viejo = nuevo_pago(convenio)
        con_pago = nuevo_pago(convenio)
        con_pago.payment_id = "555"
        rechazado = nuevo_pago(convenio)
        rechazado.estado = Estado.REJECTED
        for pago in (viejo, con_pago, rechazado):
            pago.creado_en = hace
            pago.save()
        reciente = nuevo_pago(convenio)

        pagos = list(cliente.get(reverse(PLANES)).context["pagos"])
        assert viejo not in pagos
        assert {reciente, con_pago, rechazado} <= set(pagos)
        # Sigue en la base para auditoría.
        assert PagoSuscripcion.objects.filter(pk=viejo.pk).exists()

    def test_oculta_intentos_anteriores_a_un_aprobado(self, cliente,
                                                      convenio):
        ahora = timezone.now()
        abandonado = nuevo_pago(convenio)
        abandonado.creado_en = ahora - timedelta(minutes=20)
        abandonado.save()
        aprobado = nuevo_pago(convenio)
        aprobado.estado = Estado.APPROVED
        aprobado.payment_id = "987"
        aprobado.creado_en = ahora - timedelta(minutes=10)
        aprobado.save()
        posterior = nuevo_pago(convenio)

        pagos = list(cliente.get(reverse(PLANES)).context["pagos"])
        assert pagos == [posterior, aprobado]

    def test_retorno_con_pago_de_otro_instituto(self, cliente,
                                                otro_instituto):
        ajeno = nuevo_pago(otro_instituto.convenios.get())
        with mock.patch(GET) as get:
            respuesta = cliente.get(reverse(RETORNO, args=["success"]), {
                "payment_id": "987",
                "external_reference": ajeno.external_reference,
            }, follow=True)
        get.assert_not_called()
        assert "No encontramos ese pago" in " ".join(textos(respuesta))
        ajeno.refresh_from_db()
        assert ajeno.estado == Estado.PENDING

    def test_sin_convenio_vigente(self, cliente, convenio):
        convenio.estado = Convenio.Estado.VENCIDO
        convenio.save()
        respuesta = cliente.get(reverse(PLANES))
        assert "no tiene un convenio vigente" in respuesta.content.decode()
        with mock.patch(POST) as post:
            respuesta = cliente.post(
                reverse(CONFIRMAR, args=["pro"]), follow=True
            )
        post.assert_not_called()
        assert PagoSuscripcion.objects.count() == 0

    def test_vencimiento_marca_vencida(self, cliente, convenio):
        con_plan(convenio, Plan.PRO, timezone.localdate() - timedelta(1))
        html = cliente.get(reverse(PLANES)).content.decode()
        convenio.refresh_from_db()
        assert convenio.estado_suscripcion == EstadoSuscripcion.VENCIDA
        assert "Vencida" in html
        assert "Renovar este plan" in html


# ---------------------------------------------------------------------
# Confirmación previa y preferencia de Checkout Pro
# ---------------------------------------------------------------------
class PreciosTests:
    def test_montos_de_la_propuesta(self):
        assert planes.obtener(Plan.BASICO).precio == Decimal("0")
        assert planes.obtener(Plan.PRO).precio == Decimal("60000")
        assert planes.obtener(Plan.DESTACADO).precio == Decimal("120000")

    def test_preferencia_del_destacado(self, cliente):
        preferencia = Respuesta({
            "id": "pref", "init_point": "https://mp.example/init",
        })
        with mock.patch(POST, return_value=preferencia) as post:
            cliente.post(reverse(CONFIRMAR, args=["destacado"]))
        item, = post.call_args.kwargs["json"]["items"]
        assert item["unit_price"] == 120000
        assert item["currency_id"] == "ARS"
        assert PagoSuscripcion.objects.get().monto == Decimal("120000")


class PreferenciaTests:
    def test_confirmacion_previa(self, cliente):
        respuesta = cliente.get(reverse(CONFIRMAR, args=["destacado"]))
        html = respuesta.content.decode()
        assert respuesta.status_code == 200
        assert "Confirmar y pagar con Mercado Pago" in html
        assert "$120.000 ARS" in html
        assert "Mensual" in html
        assert PagoSuscripcion.objects.count() == 0

    def test_crea_preferencia_y_redirige(self, cliente, convenio, lector):
        preferencia = Respuesta({
            "id": "123-pref", "init_point": "https://mp.example/init",
            "sandbox_init_point": "https://sandbox.mp.example/init",
        }, 201)
        with mock.patch(POST, return_value=preferencia) as post:
            respuesta = cliente.post(reverse(CONFIRMAR, args=["pro"]))

        assert respuesta.status_code == 302
        # Siempre init_point, aunque venga sandbox_init_point.
        assert respuesta.url == "https://mp.example/init"
        pago = PagoSuscripcion.objects.get()
        assert pago.estado == Estado.PENDING
        assert pago.preference_id == "123-pref"
        assert pago.monto == Decimal("60000.00")
        assert pago.convenio == convenio and pago.usuario == lector

        url, = post.call_args.args
        assert url.endswith("/checkout/preferences")
        cuerpo = post.call_args.kwargs["json"]
        item, = cuerpo["items"]
        assert item["quantity"] == 1
        assert item["currency_id"] == "ARS"
        assert item["unit_price"] == 60000
        assert "ESTUGUIA" in item["title"] and "Pro" in item["title"]
        assert cuerpo["external_reference"] == pago.external_reference
        # Sitio local: Mercado Pago rechaza back_urls y webhooks locales
        # (el checkout termina en «Algo anduvo mal»), así que no van.
        assert "back_urls" not in cuerpo
        assert "auto_return" not in cuerpo
        assert "notification_url" not in cuerpo
        # Sin payer: paga quien inicia sesión en Mercado Pago.
        assert "payer" not in cuerpo
        cabeceras = post.call_args.kwargs["headers"]
        assert cabeceras["Authorization"] == "Bearer TEST-1234-token"
        assert cabeceras["X-Idempotency-Key"] == pago.external_reference
        assert post.call_args.kwargs["timeout"]

    def test_produccion_usa_init_point_y_webhook(self, cliente, settings):
        settings.MERCADOPAGO_ACCESS_TOKEN = "APP_USR-1234"
        settings.SITIO_URL = "https://estuguia.example"
        preferencia = Respuesta({
            "id": "pref", "init_point": "https://mp.example/init",
            "sandbox_init_point": "https://sandbox.mp.example/init",
        })
        with mock.patch(POST, return_value=preferencia) as post:
            respuesta = cliente.post(reverse(CONFIRMAR, args=["pro"]))
        assert respuesta.url == "https://mp.example/init"
        cuerpo = post.call_args.kwargs["json"]
        assert cuerpo["notification_url"] == (
            "https://estuguia.example/pagos/mercadopago/webhook/"
        )
        assert cuerpo["back_urls"] == {
            resultado: "https://estuguia.example/panel/instituto/planes/"
            f"retorno/{resultado}/"
            for resultado in ("success", "failure", "pending")
        }
        assert cuerpo["auto_return"] == "approved"
        assert "payer" not in cuerpo

    def test_webhook_local_no_se_envia(self, cliente, settings):
        settings.MERCADOPAGO_NOTIFICATION_URL = (
            "http://127.0.0.1:8000/pagos/mercadopago/webhook/"
        )
        preferencia = Respuesta({"id": "p", "init_point": "https://mp/i"})
        with mock.patch(POST, return_value=preferencia) as post:
            cliente.post(reverse(CONFIRMAR, args=["pro"]))
        assert "notification_url" not in post.call_args.kwargs["json"]

    @pytest.mark.parametrize("url, publica", [
        ("https://estuguia.example/x/", True),
        ("http://estuguia.example/x/", False),
        ("https://localhost:8000/x/", False),
        ("https://127.0.0.1/x/", False),
        ("http://127.0.0.1:8000/x/", False),
        ("https://algo.localhost/x/", False),
        ("", False),
    ])
    def test_url_publica(self, url, publica):
        assert services.url_publica(url) is publica

    def test_prueba_app_usr_usa_init_point(self, cliente, settings):
        # El sandbox_init_point heredado rompe el login de los TESTUSER.
        settings.MERCADOPAGO_ACCESS_TOKEN = "APP_USR-prueba"
        preferencia = Respuesta({
            "id": "pref",
            "init_point": "https://www.mercadopago.com.ar/checkout/v1/r",
            "sandbox_init_point": "https://sandbox.mercadopago.com.ar/r",
        })
        with mock.patch(POST, return_value=preferencia):
            respuesta = cliente.post(reverse(CONFIRMAR, args=["pro"]))
        assert respuesta.url == (
            "https://www.mercadopago.com.ar/checkout/v1/r"
        )

    def test_sin_init_point_usa_el_de_sandbox(self):
        assert mercadopago.url_de_pago(
            {"sandbox_init_point": "https://sandbox.mp.example/init"}
        ) == "https://sandbox.mp.example/init"

    def test_error_de_mercado_pago(self, cliente):
        with mock.patch(POST, return_value=Respuesta({}, 500)):
            respuesta = cliente.post(
                reverse(CONFIRMAR, args=["pro"]), follow=True
            )
        assert respuesta.redirect_chain[-1][0] == reverse(PLANES)
        assert "No pudimos conectar con Mercado Pago" in " ".join(
            textos(respuesta)
        )
        assert PagoSuscripcion.objects.get().estado == Estado.CANCELLED

    def test_sin_access_token_no_rompe(self, cliente, settings):
        settings.MERCADOPAGO_ACCESS_TOKEN = ""
        settings.DEBUG = True
        html = cliente.get(reverse(PLANES)).content.decode()
        assert "MERCADOPAGO_ACCESS_TOKEN" in html
        with mock.patch(POST) as post:
            respuesta = cliente.post(
                reverse(CONFIRMAR, args=["pro"]), follow=True
            )
        post.assert_not_called()
        assert respuesta.status_code == 200
        assert "todavía no están habilitados" in " ".join(textos(respuesta))
        assert PagoSuscripcion.objects.count() == 0

    def test_plan_actual_no_se_vuelve_a_contratar(self, cliente):
        respuesta = cliente.post(
            reverse(CONFIRMAR, args=["basico"]), follow=True
        )
        assert "ya es tu plan actual" in " ".join(textos(respuesta))


class BajaABasicoTests:
    def test_pasa_a_basico_sin_mercado_pago(self, cliente, convenio):
        con_plan(convenio, Plan.PRO, timezone.localdate() + timedelta(10))
        html = cliente.get(
            reverse(CONFIRMAR, args=["basico"])
        ).content.decode()
        assert "no se reintegran" in html
        with mock.patch(POST) as post, mock.patch(GET) as get:
            respuesta = cliente.post(
                reverse(CONFIRMAR, args=["basico"]), follow=True
            )
        post.assert_not_called()
        get.assert_not_called()
        convenio.refresh_from_db()
        assert convenio.plan == Plan.BASICO
        assert convenio.estado_suscripcion == EstadoSuscripcion.ACTIVA
        assert convenio.suscripcion_vence is None
        assert "pasó al Plan Básico" in " ".join(textos(respuesta))
        assert Auditoria.objects.filter(
            entidad="catalogo.Convenio", entidad_id=convenio.pk,
            campo="plan", valor_nuevo="basico",
        ).exists()


# ---------------------------------------------------------------------
# Retorno desde Mercado Pago
# ---------------------------------------------------------------------
class RetornoTests:
    def test_aprobado_verificado_activa_el_plan(self, cliente, convenio):
        pago = nuevo_pago(convenio)
        with mock.patch(GET, return_value=pago_mp(pago)) as get:
            respuesta = cliente.get(reverse(RETORNO, args=["success"]), {
                "payment_id": "987", "status": "approved",
                "external_reference": pago.external_reference,
            }, follow=True)

        assert get.call_args.args[0].endswith("/v1/payments/987")
        hoy = timezone.localdate()
        convenio.refresh_from_db()
        assert convenio.plan == Plan.PRO
        assert convenio.estado_suscripcion == EstadoSuscripcion.ACTIVA
        assert convenio.suscripcion_inicio == hoy
        assert convenio.suscripcion_vence == hoy + timedelta(days=29)
        pago.refresh_from_db()
        assert pago.estado == Estado.APPROVED
        assert pago.payment_id == "987"
        assert pago.aprobado_en is not None
        assert pago.periodo_hasta == convenio.suscripcion_vence
        # Metadatos mínimos: sin datos del pagador.
        assert pago.metadatos["pago_mp"]["status"] == "approved"
        assert "payer" not in pago.metadatos["pago_mp"]
        assert "Pago aprobado" in " ".join(textos(respuesta))
        assert Auditoria.objects.filter(
            entidad="catalogo.Convenio", entidad_id=convenio.pk,
            campo="plan", valor_anterior="basico", valor_nuevo="pro",
        ).exists()

    def test_parametros_de_la_url_no_alcanzan(self, cliente, convenio):
        pago = nuevo_pago(convenio)
        respuesta_api = pago_mp(pago, status="pending")
        with mock.patch(GET, return_value=respuesta_api):
            respuesta = cliente.get(reverse(RETORNO, args=["success"]), {
                "payment_id": "987", "status": "approved",
                "collection_status": "approved",
                "external_reference": pago.external_reference,
            }, follow=True)
        convenio.refresh_from_db()
        pago.refresh_from_db()
        assert convenio.plan == Plan.BASICO
        assert convenio.estado_suscripcion == EstadoSuscripcion.ACTIVA
        assert pago.estado == Estado.PENDING
        assert "pendiente de acreditación" in " ".join(textos(respuesta))

    def test_pago_de_otra_preferencia(self, cliente, convenio):
        pago = nuevo_pago(convenio)
        otro = nuevo_pago(convenio)
        with mock.patch(GET, return_value=pago_mp(otro)):
            respuesta = cliente.get(reverse(RETORNO, args=["success"]), {
                "payment_id": "987",
                "external_reference": pago.external_reference,
            }, follow=True)
        convenio.refresh_from_db()
        assert convenio.plan == Plan.BASICO
        assert "no corresponde" in " ".join(textos(respuesta))

    def test_rechazado(self, cliente, convenio):
        pago = nuevo_pago(convenio)
        with mock.patch(GET, return_value=pago_mp(pago, "rejected")):
            respuesta = cliente.get(reverse(RETORNO, args=["failure"]), {
                "payment_id": "987",
                "external_reference": pago.external_reference,
            }, follow=True)
        pago.refresh_from_db()
        convenio.refresh_from_db()
        assert pago.estado == Estado.REJECTED
        assert convenio.plan == Plan.BASICO
        html = respuesta.content.decode()
        assert "rechazó el pago" in " ".join(textos(respuesta))
        assert "Reintentar" in html

    def test_monto_distinto_no_activa(self, cliente, convenio):
        pago = nuevo_pago(convenio)
        with mock.patch(GET, return_value=pago_mp(pago, monto=1)):
            cliente.get(reverse(RETORNO, args=["success"]), {
                "payment_id": "987",
                "external_reference": pago.external_reference,
            })
        pago.refresh_from_db()
        convenio.refresh_from_db()
        assert pago.estado == Estado.REJECTED
        assert convenio.plan == Plan.BASICO

    def test_volver_sin_pagar_cancela(self, cliente, convenio):
        pago = nuevo_pago(convenio)
        with mock.patch(GET) as get:
            respuesta = cliente.get(reverse(RETORNO, args=["failure"]), {
                "external_reference": pago.external_reference,
                "payment_id": "null",
            }, follow=True)
        get.assert_not_called()
        pago.refresh_from_db()
        assert pago.estado == Estado.CANCELLED
        assert "no se completó" in " ".join(textos(respuesta))

    def test_api_caida(self, cliente, convenio):
        pago = nuevo_pago(convenio)
        with mock.patch(GET, return_value=Respuesta({}, 503)):
            respuesta = cliente.get(reverse(RETORNO, args=["success"]), {
                "payment_id": "987",
                "external_reference": pago.external_reference,
            }, follow=True)
        assert respuesta.status_code == 200
        assert "no pudimos confirmar" in " ".join(textos(respuesta))
        pago.refresh_from_db()
        assert pago.estado == Estado.PENDING

    def test_resultado_invalido(self, cliente):
        assert cliente.get(
            reverse(RETORNO, args=["otro"])
        ).status_code == 404


# ---------------------------------------------------------------------
# Webhook
# ---------------------------------------------------------------------
def notificar(client, data_id="987", cabeceras=None):
    return client.post(
        reverse(WEBHOOK) + f"?data.id={data_id}&type=payment",
        data=json.dumps({"type": "payment", "data": {"id": data_id}}),
        content_type="application/json",
        headers=cabeceras or {},
    )


def firma(secreto, data_id, request_id, ts="1700000000"):
    manifiesto = f"id:{data_id};request-id:{request_id};ts:{ts};"
    v1 = hmac.new(
        secreto.encode(), manifiesto.encode(), hashlib.sha256
    ).hexdigest()
    return {"x-signature": f"ts={ts},v1={v1}", "x-request-id": request_id}


class WebhookTests:
    def test_aprobado_activa_y_es_idempotente(self, client, convenio):
        pago = nuevo_pago(convenio, plan=Plan.DESTACADO, monto="120000")
        with mock.patch(GET, return_value=pago_mp(pago)):
            assert notificar(client).status_code == 200
            assert notificar(client).status_code == 200
        convenio.refresh_from_db()
        assert convenio.plan == Plan.DESTACADO
        assert convenio.suscripcion_vence == (
            timezone.localdate() + timedelta(days=29)
        )
        pago.refresh_from_db()
        assert pago.estado == Estado.APPROVED
        assert [e["origen"] for e in pago.metadatos["eventos"]] == [
            "webhook", "webhook"
        ]

    def test_renovacion_suma_el_periodo(self, client, convenio):
        vence = timezone.localdate() + timedelta(days=5)
        con_plan(convenio, Plan.PRO, vence)
        pago = nuevo_pago(convenio)
        with mock.patch(GET, return_value=pago_mp(pago)):
            notificar(client)
        convenio.refresh_from_db()
        assert convenio.suscripcion_vence == vence + timedelta(days=30)

    def test_pendiente_y_luego_rechazado(self, client, convenio):
        con_plan(convenio, Plan.PRO, timezone.localdate() - timedelta(3),
                 estado=EstadoSuscripcion.VENCIDA)
        pago = nuevo_pago(convenio)
        with mock.patch(GET, return_value=pago_mp(pago, "in_process")):
            notificar(client)
        convenio.refresh_from_db()
        assert convenio.estado_suscripcion == (
            EstadoSuscripcion.PENDIENTE_PAGO
        )
        with mock.patch(GET, return_value=pago_mp(pago, "rejected")):
            notificar(client)
        convenio.refresh_from_db()
        pago.refresh_from_db()
        assert pago.estado == Estado.REJECTED
        assert convenio.estado_suscripcion == EstadoSuscripcion.VENCIDA

    def test_devolucion_cancela_el_periodo(self, client, convenio):
        pago = nuevo_pago(convenio)
        with mock.patch(GET, return_value=pago_mp(pago)):
            notificar(client)
        with mock.patch(GET, return_value=pago_mp(pago, "refunded")):
            notificar(client)
        convenio.refresh_from_db()
        pago.refresh_from_db()
        assert pago.estado == Estado.CANCELLED
        assert convenio.estado_suscripcion == EstadoSuscripcion.CANCELADA

    def test_pago_ajeno_se_ignora(self, client, convenio):
        respuesta = Respuesta({
            "id": 5, "status": "approved", "transaction_amount": 60000,
            "currency_id": "ARS", "external_reference": "otra-tienda",
        })
        with mock.patch(GET, return_value=respuesta):
            assert notificar(client, "5").status_code == 200
        convenio.refresh_from_db()
        assert convenio.plan == Plan.BASICO

    def test_otros_avisos_no_consultan(self, client):
        with mock.patch(GET) as get:
            respuesta = client.post(
                reverse(WEBHOOK) + "?topic=merchant_order&id=1"
            )
        assert respuesta.status_code == 200
        get.assert_not_called()

    def test_solo_post(self, client):
        assert client.get(reverse(WEBHOOK)).status_code == 405

    def test_firma_invalida(self, client, convenio, settings):
        settings.MERCADOPAGO_WEBHOOK_SECRET = "secreto"
        pago = nuevo_pago(convenio)
        with mock.patch(GET, return_value=pago_mp(pago)) as get:
            respuesta = notificar(client, cabeceras=firma(
                "otro-secreto", "987", "req-1"
            ))
            sin_firma = notificar(client)
        assert respuesta.status_code == 401
        assert sin_firma.status_code == 401
        get.assert_not_called()

    def test_firma_valida(self, client, convenio, settings):
        settings.MERCADOPAGO_WEBHOOK_SECRET = "secreto"
        pago = nuevo_pago(convenio)
        with mock.patch(GET, return_value=pago_mp(pago)):
            respuesta = notificar(
                client, cabeceras=firma("secreto", "987", "req-1")
            )
        assert respuesta.status_code == 200
        convenio.refresh_from_db()
        assert convenio.plan == Plan.PRO

    def test_api_caida_pide_reintento(self, client, convenio):
        nuevo_pago(convenio)
        with mock.patch(GET, return_value=Respuesta({}, 500)):
            assert notificar(client).status_code == 502


class SincronizacionTests:
    """Sin retorno ni webhook (sitio local), el panel busca el pago."""

    @staticmethod
    def api(pago, status="approved"):
        def responder(url, **kwargs):
            if url.endswith("/v1/payments/search"):
                assert kwargs["params"]["external_reference"] == (
                    pago.external_reference
                )
                return Respuesta({"results": [{"id": 987, "status": status}]})
            assert url.endswith("/v1/payments/987")
            return pago_mp(pago, status)
        return responder

    def test_al_abrir_planes_se_confirma_el_pago(self, cliente, convenio):
        pago = nuevo_pago(convenio)
        with mock.patch(GET, side_effect=self.api(pago)):
            respuesta = cliente.get(reverse(PLANES))
        convenio.refresh_from_db()
        pago.refresh_from_db()
        assert pago.estado == Estado.APPROVED
        assert convenio.plan == Plan.PRO
        assert "Pago aprobado" in " ".join(textos(respuesta))
        assert pago.metadatos["eventos"][-1]["origen"] == "consulta"

    def test_rechazado(self, cliente, convenio):
        pago = nuevo_pago(convenio)
        with mock.patch(GET, side_effect=self.api(pago, "rejected")):
            respuesta = cliente.get(reverse(PLANES))
        pago.refresh_from_db()
        assert pago.estado == Estado.REJECTED
        assert "rechazó el pago" in " ".join(textos(respuesta))

    def test_sin_pago_todavia(self, cliente, convenio, sin_red):
        pago = nuevo_pago(convenio)
        respuesta = cliente.get(reverse(PLANES))
        assert sin_red.call_count == 1
        pago.refresh_from_db()
        assert pago.estado == Estado.PENDING
        assert not textos(respuesta)

    def test_mercado_pago_caido_no_rompe(self, cliente, convenio):
        nuevo_pago(convenio)
        with mock.patch(GET, return_value=Respuesta({}, 500)):
            assert cliente.get(reverse(PLANES)).status_code == 200

    def test_solo_los_pendientes_del_instituto(self, cliente, convenio,
                                               otro_instituto, sin_red):
        nuevo_pago(otro_instituto.convenios.get())
        aprobado = nuevo_pago(convenio)
        aprobado.estado = Estado.APPROVED
        aprobado.save()
        cliente.get(reverse(PLANES))
        sin_red.assert_not_called()


# ---------------------------------------------------------------------
# Ciclo de vida: vencimiento, renovación anticipada y cancelación
# ---------------------------------------------------------------------
CANCELAR = "web:panel_instituto_plan_cancelar"
MANTENER = "web:panel_instituto_plan_mantener"
COMPROBANTE = "web:panel_instituto_comprobante"


class VencimientoTests:
    def test_con_cancelacion_pasa_a_basico(self, cliente, convenio):
        vence = timezone.localdate() - timedelta(days=1)
        con_plan(convenio, Plan.PRO, vence)
        convenio.cancelar_al_vencer = True
        convenio.cancelacion_solicitada_en = timezone.now()
        convenio.save()
        cliente.get(reverse(PLANES))
        convenio.refresh_from_db()
        assert convenio.plan == Plan.BASICO
        assert convenio.estado_suscripcion == EstadoSuscripcion.ACTIVA
        assert convenio.suscripcion_vence is None
        assert convenio.suscripcion_inicio == vence + timedelta(days=1)
        assert not convenio.cancelar_al_vencer
        assert convenio.cancelacion_solicitada_en is None
        assert Auditoria.objects.filter(
            entidad="catalogo.Convenio", entidad_id=convenio.pk,
            campo="plan", valor_anterior="pro", valor_nuevo="basico",
        ).exists()

    def test_vigente_hasta_el_ultimo_dia(self, cliente, convenio):
        con_plan(convenio, Plan.PRO, timezone.localdate())
        convenio.cancelar_al_vencer = True
        convenio.save()
        cliente.get(reverse(PLANES))
        convenio.refresh_from_db()
        assert convenio.plan == Plan.PRO
        assert convenio.plan_vigente()

    def test_comando_diario(self, convenio, otro_instituto):
        ayer = timezone.localdate() - timedelta(days=1)
        con_plan(convenio, Plan.PRO, ayer)
        otro = otro_instituto.convenios.get()
        con_plan(otro, Plan.DESTACADO, ayer)
        otro.cancelar_al_vencer = True
        otro.save()
        vigente = crear_convenio(Instituto.objects.create(
            nombre="Vigente", gestion=Instituto.Gestion.PRIVADA
        ))
        con_plan(vigente, Plan.PRO, timezone.localdate() + timedelta(9))

        call_command("vencer_suscripciones", stdout=mock.Mock())

        convenio.refresh_from_db()
        otro.refresh_from_db()
        vigente.refresh_from_db()
        assert convenio.plan == Plan.PRO
        assert convenio.estado_suscripcion == EstadoSuscripcion.VENCIDA
        assert otro.plan == Plan.BASICO
        assert otro.estado_suscripcion == EstadoSuscripcion.ACTIVA
        assert vigente.estado_suscripcion == EstadoSuscripcion.ACTIVA


class RenovacionAnticipadaTests:
    def test_se_ofrece_y_se_confirma(self, cliente, convenio):
        vence = timezone.localdate() + timedelta(days=5)
        con_plan(convenio, Plan.PRO, vence)
        assert "Renovar 30 días más" in cliente.get(
            reverse(PLANES)
        ).content.decode()
        html = cliente.get(reverse(CONFIRMAR, args=["pro"])).content.decode()
        assert "Renovar el Plan Pro" in html
        assert "se suma al vigente" in html
        assert "Confirmar y pagar con Mercado Pago" in html

    def test_paga_y_suma_al_vencimiento(self, cliente, convenio):
        vence = timezone.localdate() + timedelta(days=5)
        con_plan(convenio, Plan.PRO, vence)
        preferencia = Respuesta({"id": "p", "init_point": "https://mp/i"})
        with mock.patch(POST, return_value=preferencia):
            respuesta = cliente.post(reverse(CONFIRMAR, args=["pro"]))
        assert respuesta.url == "https://mp/i"
        pago = PagoSuscripcion.objects.get()
        with mock.patch(GET, return_value=pago_mp(pago)):
            notificar(cliente)
        convenio.refresh_from_db()
        pago.refresh_from_db()
        assert convenio.suscripcion_vence == vence + timedelta(days=30)
        assert pago.periodo_desde == vence + timedelta(days=1)


class CancelacionProgramadaTests:
    @pytest.fixture
    def con_pro(self, convenio):
        return con_plan(
            convenio, Plan.PRO, timezone.localdate() + timedelta(days=12)
        )

    def test_boton_solo_con_plan_pago_vigente(self, cliente, convenio):
        texto = "Cancelar plan al finalizar el período"
        assert texto not in cliente.get(reverse(PLANES)).content.decode()
        con_plan(convenio, Plan.PRO, timezone.localdate() + timedelta(3))
        assert texto in cliente.get(reverse(PLANES)).content.decode()

    def test_programar_y_mantener(self, cliente, con_pro):
        with mock.patch(POST) as post, mock.patch(GET) as get:
            respuesta = cliente.post(reverse(CANCELAR), follow=True)
        post.assert_not_called()
        get.assert_not_called()
        con_pro.refresh_from_db()
        assert con_pro.cancelar_al_vencer
        assert con_pro.cancelacion_solicitada_en is not None
        # Conserva el plan y los días pagados.
        assert con_pro.plan == Plan.PRO and con_pro.plan_vigente()
        vence = f"{con_pro.suscripcion_vence:%d/%m/%Y}"
        assert vence in " ".join(textos(respuesta))
        html = respuesta.content.decode()
        assert "Mantener plan" in html
        assert "pasás al Plan Básico (gratuito)" in html
        assert "Cancelar plan al finalizar el período" not in html

        respuesta = cliente.post(reverse(MANTENER), follow=True)
        con_pro.refresh_from_db()
        assert not con_pro.cancelar_al_vencer
        assert con_pro.cancelacion_solicitada_en is None
        assert "mantenés el Plan Pro" in " ".join(textos(respuesta))
        assert Auditoria.objects.filter(
            entidad="catalogo.Convenio", entidad_id=con_pro.pk,
            campo="cancelar_al_vencer",
        ).count() == 2

    def test_basico_no_se_cancela(self, cliente, convenio):
        respuesta = cliente.post(reverse(CANCELAR), follow=True)
        convenio.refresh_from_db()
        assert not convenio.cancelar_al_vencer
        assert "Solo se puede cancelar" in " ".join(textos(respuesta))
        respuesta = cliente.post(reverse(MANTENER), follow=True)
        assert "No hay una cancelación" in " ".join(textos(respuesta))

    def test_solo_post_y_solo_institutos(self, client, cliente, estudiante,
                                         con_pro):
        assert cliente.get(reverse(CANCELAR)).status_code == 405
        assert cliente.get(reverse(MANTENER)).status_code == 405
        client.force_login(estudiante)
        assert client.post(reverse(CANCELAR)).url == reverse("web:inicio")
        con_pro.refresh_from_db()
        assert not con_pro.cancelar_al_vencer

    def test_confirmacion_del_basico_la_recomienda(self, cliente, con_pro):
        html = cliente.get(
            reverse(CONFIRMAR, args=["basico"])
        ).content.decode()
        assert "Cancelar al finalizar el período" in html
        assert "Pasar al Plan Básico hoy" in html
        assert reverse(CANCELAR) in html

    def test_pagar_de_nuevo_deshace_la_cancelacion(self, client, con_pro):
        vence = con_pro.suscripcion_vence
        con_pro.cancelar_al_vencer = True
        con_pro.save()
        pago = nuevo_pago(con_pro)
        with mock.patch(GET, return_value=pago_mp(pago)):
            notificar(client)
        con_pro.refresh_from_db()
        assert not con_pro.cancelar_al_vencer
        assert con_pro.suscripcion_vence == vence + timedelta(days=30)

    def test_pasar_a_basico_hoy_la_limpia(self, cliente, con_pro):
        con_pro.cancelar_al_vencer = True
        con_pro.save()
        cliente.post(reverse(CONFIRMAR, args=["basico"]))
        con_pro.refresh_from_db()
        assert con_pro.plan == Plan.BASICO
        assert not con_pro.cancelar_al_vencer


class ComprobanteTests:
    @pytest.fixture
    def aprobado(self, convenio):
        pago = nuevo_pago(convenio)
        pago.estado = Estado.APPROVED
        pago.payment_id = "194833061752"
        pago.aprobado_en = timezone.now()
        pago.periodo_desde = date(2026, 12, 12)
        pago.periodo_hasta = date(2027, 1, 10)
        pago.metadatos = {"pago_mp": {"payment_type_id": "credit_card"}}
        pago.save()
        return pago

    def test_detalle_del_pago_aprobado(self, cliente, aprobado):
        respuesta = cliente.get(reverse(COMPROBANTE, args=[aprobado.pk]))
        assert respuesta.status_code == 200
        html = respuesta.content.decode()
        assert "n.º 194833061752" in html
        assert aprobado.external_reference in html
        assert "Del 12/12/2026 al 10/1/2027" in html
        assert "Plan Pro" in html and "$60.000" in html
        assert "Tarjeta de crédito" in html

    def test_enlace_en_el_historial(self, cliente, aprobado):
        html = cliente.get(reverse(PLANES)).content.decode()
        assert reverse(COMPROBANTE, args=[aprobado.pk]) in html
        assert "Ver comprobante" in html

    def test_solo_pagos_aprobados_propios(self, cliente, convenio,
                                          otro_instituto):
        pendiente = nuevo_pago(convenio)
        ajeno = nuevo_pago(otro_instituto.convenios.get())
        ajeno.estado = Estado.APPROVED
        ajeno.save()
        for pago in (pendiente, ajeno):
            assert cliente.get(
                reverse(COMPROBANTE, args=[pago.pk])
            ).status_code == 404

    def test_visitante_va_al_login(self, client, aprobado):
        respuesta = client.get(reverse(COMPROBANTE, args=[aprobado.pk]))
        assert reverse("web:ingresar") in respuesta.url


class FirmaTests:
    def test_manifiesto_oficial(self):
        cabeceras = firma("clave", "123abc", "req-9", ts="1704908010")
        assert mercadopago.firma_valida(
            cabeceras["x-signature"], "req-9", "123ABC", secreto="clave"
        )

    def test_sin_secreto_o_sin_cabecera(self):
        assert not mercadopago.firma_valida("ts=1,v1=x", "r", "1",
                                            secreto="")
        assert not mercadopago.firma_valida("", "r", "1", secreto="clave")
        assert not mercadopago.firma_valida("v1=x", "r", "1",
                                            secreto="clave")


# ---------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------
class AdminTests:
    def test_pagos_solo_lectura(self, cliente_admin, convenio):
        pago = nuevo_pago(convenio)
        lista = reverse("admin:suscripciones_pagosuscripcion_changelist")
        assert cliente_admin.get(lista).status_code == 200
        assert cliente_admin.get(
            reverse("admin:suscripciones_pagosuscripcion_add")
        ).status_code == 403
        detalle = reverse(
            "admin:suscripciones_pagosuscripcion_change", args=[pago.pk]
        )
        respuesta = cliente_admin.get(detalle)
        assert respuesta.status_code == 200
        assert pago.external_reference in respuesta.content.decode()
        assert cliente_admin.post(detalle, {}).status_code == 403
        assert cliente_admin.post(reverse(
            "admin:suscripciones_pagosuscripcion_delete", args=[pago.pk]
        ), {"post": "yes"}).status_code == 403
        assert PagoSuscripcion.objects.filter(pk=pago.pk).exists()

    def test_convenio_muestra_plan_y_pagos(self, cliente_admin, convenio):
        nuevo_pago(convenio)
        html = cliente_admin.get(reverse(
            "admin:catalogo_convenio_change", args=[convenio.pk]
        )).content.decode()
        assert "Suscripción institucional" in html
        assert "Ver 1 pago(s)" in html
        lista = cliente_admin.get(
            reverse("admin:catalogo_convenio_changelist")
        ).content.decode()
        assert "Básico" in lista
