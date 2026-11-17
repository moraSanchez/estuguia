"""Registro de eventos de uso: deduplicación diaria y exclusión de bots
(RF13, Sección 3.3)."""
from datetime import timedelta

import pytest

from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory
from django.utils import timezone

from apps.estadisticas import services
from apps.estadisticas.models import EventoUso

from .conftest import NAVEGADOR

pytestmark = pytest.mark.django_db
Tipo = EventoUso.Tipo


def pedido(usuario=None, agente=NAVEGADOR, ip="200.1.2.3", metodo="get",
           **extra):
    request = getattr(RequestFactory(), metodo)(
        "/carreras/1/", HTTP_USER_AGENT=agente, REMOTE_ADDR=ip, **extra
    )
    request.user = usuario or AnonymousUser()
    return request


class DeduplicacionTests:
    def test_una_vista_por_usuario_y_dia(self, publicada, estudiante):
        assert services.registrar_vista(pedido(estudiante), carrera=publicada)
        assert not services.registrar_vista(
            pedido(estudiante), carrera=publicada
        )
        evento = EventoUso.objects.get()
        assert evento.tipo == Tipo.VISTA_CARRERA
        assert evento.usuario == estudiante
        assert evento.instituto_id == publicada.instituto_id
        assert evento.dia == timezone.localdate()

    def test_otro_dia_cuenta_de_nuevo(self, publicada, estudiante):
        services.registrar_vista(pedido(estudiante), carrera=publicada)
        EventoUso.objects.update(dia=timezone.localdate() - timedelta(1))
        assert services.registrar_vista(pedido(estudiante), carrera=publicada)
        assert EventoUso.objects.count() == 2

    def test_visitantes_anonimos(self, publicada):
        assert services.registrar_vista(pedido(), carrera=publicada)
        # Mismo navegador e IP: no se vuelve a contar.
        assert not services.registrar_vista(pedido(), carrera=publicada)
        # Otra IP: otra persona.
        assert services.registrar_vista(
            pedido(ip="181.4.5.6"), carrera=publicada
        )
        assert EventoUso.objects.filter(usuario=None).count() == 2

    def test_la_huella_no_guarda_la_ip(self, publicada):
        services.registrar_vista(pedido(ip="200.1.2.3"), carrera=publicada)
        visitante = EventoUso.objects.get().visitante
        assert len(visitante) == 64
        assert "200.1.2.3" not in visitante

    def test_vista_de_instituto(self, publicada):
        instituto = publicada.instituto
        assert services.registrar_vista(pedido(), instituto=instituto)
        assert not services.registrar_vista(pedido(), instituto=instituto)
        evento = EventoUso.objects.get()
        assert evento.tipo == Tipo.VISTA_INSTITUTO
        assert evento.carrera is None

    def test_restriccion_unica_en_la_base(self, publicada):
        dia = timezone.localdate()
        datos = dict(tipo=Tipo.VISTA_CARRERA, carrera=publicada,
                     visitante="abc", dia=dia)
        EventoUso.objects.create(**datos)
        EventoUso.objects.bulk_create(
            [EventoUso(**datos)], ignore_conflicts=True
        )
        assert EventoUso.objects.count() == 1


class ExclusionesTests:
    @pytest.mark.parametrize("agente", [
        "", "Googlebot/2.1 (+http://www.google.com/bot.html)",
        "curl/8.4.0", "python-requests/2.32", "Mozilla/5.0 HeadlessChrome",
        "facebookexternalhit/1.1",
    ])
    def test_bots_no_cuentan(self, publicada, agente):
        assert not services.registrar_vista(
            pedido(agente=agente), carrera=publicada
        )
        assert not EventoUso.objects.exists()

    def test_precarga_no_cuenta(self, publicada):
        assert not services.registrar_vista(
            pedido(HTTP_SEC_PURPOSE="prefetch"), carrera=publicada
        )

    def test_head_no_cuenta(self, publicada):
        assert not services.registrar_vista(
            pedido(metodo="head"), carrera=publicada
        )

    def test_equipo_no_cuenta(self, publicada, administradora):
        assert not services.registrar_vista(
            pedido(administradora), carrera=publicada
        )

    def test_ip_detras_del_proxy(self, settings):
        settings.ESTADISTICAS_PROXIES_CONFIABLES = 1
        request = pedido(
            HTTP_X_FORWARDED_FOR="1.1.1.1, 190.2.3.4", ip="10.0.0.1"
        )
        # La primera la puede inventar el cliente; vale la que agregó el
        # proxy.
        assert services.ip_cliente(request) == "190.2.3.4"
        settings.ESTADISTICAS_PROXIES_CONFIABLES = 0
        assert services.ip_cliente(request) == "10.0.0.1"


class InteraccionesTests:
    def test_favorito_una_vez_por_dia(self, publicada, estudiante):
        assert services.registrar_interaccion(
            estudiante, publicada, Tipo.FAVORITO
        )
        assert not services.registrar_interaccion(
            estudiante, publicada, Tipo.FAVORITO
        )
        assert EventoUso.objects.filter(tipo=Tipo.FAVORITO).count() == 1

    def test_solicitud_se_registra(self, publicada, estudiante):
        services.registrar_interaccion(
            estudiante, publicada, Tipo.SOLICITUD_INFORMACION
        )
        evento = EventoUso.objects.get()
        assert evento.tipo == Tipo.SOLICITUD_INFORMACION
        assert evento.instituto_id == publicada.instituto_id

    def test_tipo_invalido(self, publicada, estudiante):
        with pytest.raises(ValueError):
            services.registrar_interaccion(
                estudiante, publicada, Tipo.VISTA_CARRERA
            )
