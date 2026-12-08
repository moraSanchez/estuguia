"""Bandeja de consultas del instituto en su panel.

Cubre el acceso del lector institucional a las consultas de su
instituto sin el enlace del correo, el aislamiento entre institutos y la
barra de navegación según el rol.
"""
from datetime import date, timedelta

import pytest

from django.core import mail
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio, Instituto
from apps.cuentas.models import Usuario
from apps.estadisticas.models import AccesoInstitucional
from apps.interacciones import services
from apps.interacciones.models import Lead, MensajeLead

pytestmark = pytest.mark.django_db

CONSULTA = "¿Hay cupo para el turno noche?"
BANDEJA = "web:panel_instituto_consultas"


def publicar(carrera):
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    Convenio.objects.create(
        instituto=carrera.instituto, tipo=Convenio.Tipo.PILOTO,
        email_contacto=f"admisiones{carrera.instituto.pk}@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )
    return carrera


def crear_lector(django_user_model, instituto, email):
    usuario = django_user_model.objects.create_user(
        email=email, password="clave-segura-123", nombre="Difusión",
        rol=Usuario.Rol.LECTOR_INSTITUCIONAL,
    )
    AccesoInstitucional.objects.create(usuario=usuario, instituto=instituto)
    return usuario


@pytest.fixture
def publicada(carrera):
    return publicar(carrera)


@pytest.fixture
def lector(django_user_model, publicada):
    return crear_lector(
        django_user_model, publicada.instituto, "difusion@instituto.example"
    )


@pytest.fixture
def otra_carrera(area, fuente):
    instituto = Instituto.objects.create(
        nombre="Otro Instituto", gestion=Instituto.Gestion.ESTATAL
    )
    return publicar(Carrera.objects.create(
        instituto=instituto, area=area, nombre="Enfermería",
        titulo="Enfermero/a", duracion_anios=3, fuente=fuente,
    ))


@pytest.fixture
def otro_lector(django_user_model, otra_carrera):
    return crear_lector(
        django_user_model, otra_carrera.instituto, "otro@instituto.example"
    )


@pytest.fixture
def lead(publicada, estudiante):
    lead, _ = services.solicitar_informacion(
        estudiante, publicada, consentimiento=True, consulta=CONSULTA
    )
    mail.outbox.clear()
    return lead


@pytest.fixture
def lead_ajeno(otra_carrera, estudiante):
    lead, _ = services.solicitar_informacion(
        estudiante, otra_carrera, consentimiento=True, consulta="Ajena"
    )
    mail.outbox.clear()
    return lead


def url_consulta(lead):
    return reverse("web:panel_instituto_consulta", args=[lead.pk])


class BandejaInstitutoTests:
    def test_lista_las_consultas_de_su_instituto(
        self, client, lector, lead, lead_ajeno
    ):
        client.force_login(lector)

        respuesta = client.get(reverse(BANDEJA))

        assert respuesta.status_code == 200
        consultas = respuesta.context["consultas"]
        assert [c.pk for c in consultas] == [lead.pk]
        fila = consultas[0]
        assert fila.sin_leer == 1
        assert fila.sin_responder
        assert fila.cantidad_mensajes == 1
        html = respuesta.content.decode()
        assert lead.usuario.nombre in html
        assert lead.carrera.nombre in html
        assert url_consulta(lead) in html

    def test_no_lista_revocadas_ni_no_entregadas(
        self, client, lector, lead, publicada, django_user_model
    ):
        otra = django_user_model.objects.create_user(
            email="otra@example.com", password="clave-segura-123",
            nombre="Sol", declara_mayor_18=True,
        )
        no_entregado, _ = services.solicitar_informacion(
            otra, publicada, consentimiento=True
        )
        Lead.objects.filter(pk=no_entregado.pk).update(
            estado=Lead.Estado.ERROR_ENVIO
        )
        services.revocar_consentimiento(lead)
        client.force_login(lector)

        respuesta = client.get(reverse(BANDEJA))

        assert respuesta.context["consultas"] == []
        assert lead.usuario.email not in respuesta.content.decode()

    def test_abre_la_conversacion_sin_token(self, client, lector, lead):
        # Aunque el enlace del correo haya vencido.
        Lead.objects.filter(pk=lead.pk).update(
            token_vence_en=timezone.now() - timedelta(days=1)
        )
        client.force_login(lector)

        respuesta = client.get(url_consulta(lead))

        assert respuesta.status_code == 200
        html = respuesta.content.decode()
        assert CONSULTA in html
        assert lead.usuario.email in html
        assert str(lead.token_acceso) not in html
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.VISTO
        assert lead.visto_en is not None
        assert lead.mensajes.get().leido_en is not None
        assert services.consultas_pendientes_del_instituto(
            lead.carrera.instituto
        ) == 0

    def test_responde_desde_el_panel(self, client, lector, lead):
        client.force_login(lector)

        respuesta = client.post(
            url_consulta(lead), {"cuerpo": "Sí, quedan vacantes."}
        )

        assert respuesta.status_code == 302
        assert respuesta.url.startswith(url_consulta(lead))
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.EN_CONVERSACION
        assert lead.mensajes.last().remitente_tipo == (
            MensajeLead.Remitente.INSTITUTO
        )
        assert mail.outbox[0].to == [lead.usuario.email]
        fila = services.consultas_del_instituto(lead.carrera.instituto)[0]
        assert not fila.sin_responder

    def test_consulta_revocada_no_muestra_datos(self, client, lector, lead):
        services.revocar_consentimiento(lead)
        client.force_login(lector)

        respuesta = client.get(url_consulta(lead))

        assert respuesta.status_code == 302
        assert respuesta.url == reverse(BANDEJA)
        assert client.post(
            url_consulta(lead), {"cuerpo": "hola"}
        ).status_code == 302
        assert lead.mensajes.count() == 1

    def test_contador_de_pendientes(self, lector, lead):
        instituto = lead.carrera.instituto
        assert services.consultas_pendientes_del_instituto(instituto) == 1
        services.registrar_apertura_instituto(lead, por_enlace=False)
        assert services.consultas_pendientes_del_instituto(instituto) == 0
        services.enviar_mensaje_estudiante(lead, lead.usuario, "¿Y?")
        assert services.consultas_pendientes_del_instituto(instituto) == 1

    def test_la_bandeja_es_de_solo_lectura(self, client, lector):
        client.force_login(lector)
        assert client.post(reverse(BANDEJA)).status_code == 405


class AislamientoInstitutosTests:
    def test_no_ve_ni_responde_consultas_de_otro_instituto(
        self, client, lector, otro_lector, lead, lead_ajeno
    ):
        client.force_login(otro_lector)

        listado = client.get(reverse(BANDEJA)).context["consultas"]
        assert [c.pk for c in listado] == [lead_ajeno.pk]
        assert client.get(url_consulta(lead)).status_code == 404
        assert client.post(
            url_consulta(lead), {"cuerpo": "intruso"}
        ).status_code == 404
        assert lead.mensajes.count() == 1
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.ENVIADO

    def test_no_entra_a_la_bandeja_de_otro_instituto(
        self, client, lector, otra_carrera
    ):
        client.force_login(lector)
        respuesta = client.get(reverse(
            "web:panel_instituto_consultas_equipo",
            args=[otra_carrera.instituto.pk],
        ))
        assert respuesta.status_code == 404

    def test_acceso_inactivo_no_entra(self, client, lector, lead):
        AccesoInstitucional.objects.update(activo=False)
        client.force_login(lector)
        assert client.get(reverse(BANDEJA)).url == reverse("web:inicio")
        assert client.get(url_consulta(lead)).url == reverse("web:inicio")

    def test_estudiante_no_entra(self, client, estudiante, lead):
        client.force_login(estudiante)
        assert client.get(reverse(BANDEJA)).url == reverse("web:inicio")
        assert client.get(url_consulta(lead)).url == reverse("web:inicio")

    def test_visitante_va_al_login(self, client, lead):
        for url in (reverse(BANDEJA), url_consulta(lead)):
            respuesta = client.get(url)
            assert respuesta.status_code == 302
            assert reverse("web:ingresar") in respuesta.url

    def test_equipo_ve_la_bandeja_y_audita_en_el_admin(
        self, cliente_admin, lead
    ):
        respuesta = cliente_admin.get(reverse(
            "web:panel_instituto_consultas_equipo",
            args=[lead.carrera.instituto.pk],
        ))
        assert respuesta.status_code == 200
        assert respuesta.context["vista_previa"]
        detalle = cliente_admin.get(url_consulta(lead))
        assert detalle.url == reverse(
            "admin:interacciones_lead_change", args=[lead.pk]
        )
        # Mirar no cambia el estado.
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.ENVIADO


class BarraNavegacionTests:
    def test_el_instituto_ve_su_bandeja_y_no_mis_consultas(
        self, client, lector, lead
    ):
        client.force_login(lector)

        html = client.get(reverse("web:panel_instituto")).content.decode()

        assert reverse(BANDEJA) in html
        assert reverse("web:mis_consultas") not in html

    def test_mis_consultas_lleva_al_instituto_a_su_bandeja(
        self, client, lector
    ):
        client.force_login(lector)
        respuesta = client.get(reverse("web:mis_consultas"))
        assert respuesta.url == reverse(BANDEJA)

    def test_la_estudiante_ve_mis_consultas(self, client, estudiante):
        client.force_login(estudiante)
        html = client.get(reverse("web:inicio")).content.decode()
        assert reverse("web:mis_consultas") in html
        assert reverse(BANDEJA) not in html


class CsrfFormularioTests:
    """El POST real del navegador pasa el control CSRF de Django.

    Con «Referrer-Policy: no-referrer» el navegador manda «Origin: null»
    y Django responde 403; la respuesta tiene que usar «same-origin».
    """

    ORIGEN = "http://testserver"

    def _token(self, cliente, url):
        respuesta = cliente.get(url)
        assert respuesta.status_code == 200
        assert respuesta["Referrer-Policy"] == "same-origin"
        assert 'content="no-referrer"' not in respuesta.content.decode()
        return cliente.cookies["csrftoken"].value

    def test_responde_desde_el_panel_con_csrf(self, lector, lead):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(lector)
        token = self._token(cliente, url_consulta(lead))

        respuesta = cliente.post(
            url_consulta(lead),
            {"cuerpo": "Sí, quedan vacantes.", "csrfmiddlewaretoken": token},
            headers={"Origin": self.ORIGEN},
        )

        assert respuesta.status_code == 302
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.EN_CONVERSACION
        assert lead.mensajes.last().cuerpo == "Sí, quedan vacantes."

    def test_responde_desde_el_enlace_con_csrf(self, lead):
        cliente = Client(enforce_csrf_checks=True)
        url = reverse("web:consulta_instituto", args=[lead.token_acceso])
        token = self._token(cliente, url)

        respuesta = cliente.post(
            url,
            {"cuerpo": "Hola", "csrfmiddlewaretoken": token},
            headers={"Origin": self.ORIGEN},
        )

        assert respuesta.status_code == 302
        assert lead.mensajes.count() == 2

    def test_sin_token_csrf_se_rechaza(self, lector, lead):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(lector)

        respuesta = cliente.post(
            url_consulta(lead), {"cuerpo": "hola"},
            headers={"Origin": self.ORIGEN},
        )

        assert respuesta.status_code == 403
        assert lead.mensajes.count() == 1

    def test_origin_null_se_rechaza(self, lector, lead):
        # Lo que pasaba con «no-referrer»: el navegador manda Origin null.
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(lector)
        token = self._token(cliente, url_consulta(lead))

        respuesta = cliente.post(
            url_consulta(lead),
            {"cuerpo": "hola", "csrfmiddlewaretoken": token},
            headers={"Origin": "null"},
        )

        assert respuesta.status_code == 403
