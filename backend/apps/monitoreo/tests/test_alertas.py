"""Pruebas de la bandeja de alertas de cambio (RF17, CU13)."""
from datetime import timedelta

import pytest

from django.urls import reverse
from django.utils import timezone

from apps.monitoreo import selectors, services
from apps.monitoreo.models import AlertaCambio, MonitorFuente

pytestmark = pytest.mark.django_db

Prioridad = AlertaCambio.Prioridad
Estado = AlertaCambio.Estado


@pytest.fixture
def monitor(instituto):
    return MonitorFuente.objects.create(
        instituto=instituto, url="https://instituto.example/inscripcion"
    )


def _alerta(monitor, prioridad, estado=Estado.PENDIENTE, hace_dias=0):
    return AlertaCambio.objects.create(
        monitor=monitor,
        prioridad=prioridad,
        estado=estado,
        detectada_en=timezone.now() - timedelta(days=hace_dias),
        resumen_diff="Cambió la fecha de inscripción",
    )


class BandejaTests:
    def test_orden_por_estado_prioridad_y_fecha(self, monitor):
        baja = _alerta(monitor, Prioridad.BAJA)
        alta_vieja = _alerta(monitor, Prioridad.ALTA, hace_dias=3)
        alta_nueva = _alerta(monitor, Prioridad.ALTA)
        media = _alerta(monitor, Prioridad.MEDIA)
        revisada = _alerta(monitor, Prioridad.ALTA, estado=Estado.REVISADA)

        orden = list(selectors.alertas_bandeja())

        assert orden == [alta_nueva, alta_vieja, media, baja, revisada]

    def test_admin_usa_el_orden_de_la_bandeja(self, cliente_admin, monitor):
        baja = _alerta(monitor, Prioridad.BAJA)
        alta = _alerta(monitor, Prioridad.ALTA, hace_dias=5)

        respuesta = cliente_admin.get(
            reverse("admin:monitoreo_alertacambio_changelist")
        )

        assert respuesta.status_code == 200
        assert list(respuesta.context["cl"].result_list) == [alta, baja]


class MarcarRevisadasTests:
    def test_marca_solo_las_abiertas(self, monitor, administradora):
        pendiente = _alerta(monitor, Prioridad.MEDIA)
        con_error = _alerta(monitor, Prioridad.ALTA, Estado.ERROR_FUENTE)
        descartada = _alerta(monitor, Prioridad.BAJA, Estado.DESCARTADA)

        cantidad = services.marcar_alertas_revisadas(
            selectors.alertas_bandeja(), admin=administradora
        )

        assert cantidad == 2
        for alerta in (pendiente, con_error):
            alerta.refresh_from_db()
            assert alerta.estado == Estado.REVISADA
            assert alerta.revisada_por == administradora
        descartada.refresh_from_db()
        assert descartada.estado == Estado.DESCARTADA

    def test_accion_del_admin(self, cliente_admin, monitor):
        alerta = _alerta(monitor, Prioridad.ALTA)
        cliente_admin.post(
            reverse("admin:monitoreo_alertacambio_changelist"),
            {
                "action": "accion_marcar_revisadas",
                "_selected_action": [alerta.pk],
            },
        )
        alerta.refresh_from_db()
        assert alerta.estado == Estado.REVISADA


class DescartarTests:
    def _url(self, alerta):
        return reverse(
            "admin:monitoreo_alertacambio_change", args=[alerta.pk]
        )

    def test_motivo_obligatorio(self, cliente_admin, monitor):
        alerta = _alerta(monitor, Prioridad.MEDIA)
        respuesta = cliente_admin.post(self._url(alerta), {
            "estado": Estado.DESCARTADA,
            "prioridad": Prioridad.MEDIA,
            "motivo_descarte": "  ",
        })
        assert respuesta.status_code == 200
        alerta.refresh_from_db()
        assert alerta.estado == Estado.PENDIENTE

    def test_descarta_con_motivo(
        self, cliente_admin, monitor, administradora
    ):
        alerta = _alerta(monitor, Prioridad.MEDIA)
        respuesta = cliente_admin.post(self._url(alerta), {
            "estado": Estado.DESCARTADA,
            "prioridad": Prioridad.BAJA,
            "motivo_descarte": "Cambio de diseño, sin datos nuevos.",
        })
        assert respuesta.status_code == 302
        alerta.refresh_from_db()
        assert alerta.estado == Estado.DESCARTADA
        assert alerta.prioridad == Prioridad.BAJA
        assert alerta.revisada_por == administradora

    def test_no_se_crean_a_mano(self, cliente_admin):
        respuesta = cliente_admin.get(
            reverse("admin:monitoreo_alertacambio_add")
        )
        assert respuesta.status_code == 403
