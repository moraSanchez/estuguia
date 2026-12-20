"""Envío de leads por correo y revocación (RF10, CU08, CU15)."""
from datetime import date
from smtplib import SMTPException

import pytest

from django.core import mail
from django.core.mail import EmailMessage
from django.core.management import call_command
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio
from apps.interacciones import services
from apps.interacciones.models import Lead
from config.settings.base import simular_envio

pytestmark = pytest.mark.django_db


class SmtpCaido(EmailMessage):
    def send(self, fail_silently=False):
        raise SMTPException("Servidor de correo caído")


@pytest.fixture
def publicada(carrera):
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    return carrera


@pytest.fixture
def convenio(publicada):
    return Convenio.objects.create(
        instituto=publicada.instituto, tipo=Convenio.Tipo.PILOTO,
        email_contacto="admisiones@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )


def solicitar(usuario, carrera):
    return services.solicitar_informacion(
        usuario, carrera, consentimiento=True
    )


class EnvioLeadTests:
    def test_envia_al_contacto_del_convenio(
        self, publicada, convenio, estudiante
    ):
        lead, creado = solicitar(estudiante, publicada)

        assert creado
        assert lead.estado == Lead.Estado.ENVIADO
        assert len(mail.outbox) == 1
        correo = mail.outbox[0]
        assert correo.to == ["admisiones@instituto.example"]
        assert correo.reply_to == [estudiante.email]
        assert publicada.nombre in correo.subject
        # Solo nombre, contacto y carrera.
        assert estudiante.nombre in correo.body
        assert estudiante.email in correo.body
        assert publicada.nombre in correo.body

    def test_usa_el_convenio_vigente_mas_reciente(
        self, publicada, convenio, estudiante
    ):
        convenio.estado = Convenio.Estado.VENCIDO
        convenio.save()
        Convenio.objects.create(
            instituto=publicada.instituto, tipo=Convenio.Tipo.CAPTACION,
            email_contacto="nuevo@instituto.example",
            fecha_inicio=date(2026, 6, 1),
        )
        solicitar(estudiante, publicada)
        assert mail.outbox[0].to == ["nuevo@instituto.example"]

    def test_sin_consentimiento_no_crea_ni_envia(
        self, publicada, convenio, estudiante
    ):
        with pytest.raises(services.SolicitudNoPermitida):
            services.solicitar_informacion(
                estudiante, publicada, consentimiento=False
            )
        assert not Lead.objects.exists()
        assert mail.outbox == []

    def test_no_duplica_ni_reenvia(self, publicada, convenio, estudiante):
        solicitar(estudiante, publicada)
        lead, creado = solicitar(estudiante, publicada)
        assert not creado
        assert Lead.objects.count() == 1
        assert len(mail.outbox) == 1

    def test_falla_del_envio_queda_en_error_y_avisa(
        self, publicada, convenio, estudiante, administradora, monkeypatch
    ):
        monkeypatch.setattr(services, "EmailMessage", SmtpCaido)

        lead, _ = solicitar(estudiante, publicada)

        assert lead.estado == Lead.Estado.ERROR_ENVIO
        # El aviso a las administradoras sí sale.
        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == [administradora.email]
        assert f"#{lead.pk}" in mail.outbox[0].subject

    def test_volver_a_pedir_reintenta_el_envio(
        self, publicada, convenio, estudiante, monkeypatch
    ):
        monkeypatch.setattr(services, "EmailMessage", SmtpCaido)
        solicitar(estudiante, publicada)
        monkeypatch.setattr(services, "EmailMessage", EmailMessage)

        lead, creado = solicitar(estudiante, publicada)

        assert not creado
        assert lead.estado == Lead.Estado.ENVIADO
        assert Lead.objects.count() == 1

    def test_comando_reenviar_leads(
        self, publicada, convenio, estudiante, monkeypatch
    ):
        monkeypatch.setattr(services, "EmailMessage", SmtpCaido)
        lead, _ = solicitar(estudiante, publicada)
        monkeypatch.setattr(services, "EmailMessage", EmailMessage)

        call_command("reenviar_leads")

        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.ENVIADO
        assert mail.outbox[-1].to == ["admisiones@instituto.example"]

    def test_convenio_vencido_antes_del_envio_no_comparte_datos(
        self, publicada, convenio, estudiante, monkeypatch
    ):
        monkeypatch.setattr(services, "EmailMessage", SmtpCaido)
        lead, _ = solicitar(estudiante, publicada)
        monkeypatch.setattr(services, "EmailMessage", EmailMessage)
        convenio.estado = Convenio.Estado.RESCINDIDO
        convenio.save()
        mail.outbox.clear()

        assert not services.enviar_lead(lead)

        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.ERROR_ENVIO
        assert not any(
            "admisiones@instituto.example" in c.to for c in mail.outbox
        )

    def test_lead_revocado_no_se_envia(
        self, publicada, convenio, estudiante
    ):
        lead = Lead.objects.create(
            usuario=estudiante, carrera=publicada,
            estado=Lead.Estado.REVOCADO, revocado_en=timezone.now(),
        )
        assert not services.enviar_lead(lead)
        assert mail.outbox == []


class RevocacionTests:
    def test_revocar_un_lead_enviado_avisa_al_instituto(
        self, publicada, convenio, estudiante
    ):
        lead, _ = solicitar(estudiante, publicada)
        mail.outbox.clear()

        assert services.revocar_consentimiento(lead)

        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.REVOCADO
        assert lead.revocado_en is not None
        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == ["admisiones@instituto.example"]
        assert "revoc" in mail.outbox[0].body.lower()
        # Ya no se puede revocar dos veces.
        assert not services.revocar_consentimiento(lead)

    def test_revocar_un_lead_no_enviado_no_avisa(
        self, publicada, convenio, estudiante
    ):
        lead = Lead.objects.create(usuario=estudiante, carrera=publicada)
        assert services.revocar_consentimiento(lead)
        assert mail.outbox == []


@pytest.mark.parametrize("valor, simula", [
    ("True", True), ("1", True),
    # Vacío o mal escrito: ante la duda no sale ningún correo.
    ("", True), ("Ture", True), ("Si", True),
    ("False", False), (" false ", False), ("0", False), ("no", False),
    ("off", False),
])
def test_solo_un_no_explicito_habilita_el_envio_real(valor, simula):
    assert simular_envio(valor) is simula


class EnvioSimuladoTests:
    """Modo desarrollo: ningún correo sale hacia los institutos."""

    @pytest.fixture(autouse=True)
    def simulado(self, settings):
        settings.LEADS_ENVIO_SIMULADO = True

    def test_la_solicitud_queda_enviada_sin_mandar_el_correo(
        self, publicada, convenio, estudiante
    ):
        lead, creado = solicitar(estudiante, publicada)
        assert creado
        assert lead.estado == Lead.Estado.ENVIADO
        assert mail.outbox == []

    def test_los_mensajes_y_la_revocacion_tampoco_salen(
        self, publicada, convenio, estudiante
    ):
        lead, _ = solicitar(estudiante, publicada)
        services.enviar_mensaje_estudiante(lead, estudiante, "¿Hay cupo?")
        assert services.revocar_consentimiento(lead)
        assert lead.mensajes.count() == 1
        assert mail.outbox == []

    def test_la_respuesta_del_instituto_avisa_a_la_persona(
        self, publicada, convenio, estudiante
    ):
        lead, _ = solicitar(estudiante, publicada)
        services.responder_como_instituto(lead, "Sí, hay cupo.")
        assert [c.to for c in mail.outbox] == [[estudiante.email]]

    def test_reenviar_aclara_que_fue_simulado(
        self, publicada, convenio, estudiante
    ):
        Lead.objects.create(usuario=estudiante, carrera=publicada)
        nivel, texto = services.reenviar_leads(Lead.objects.all())
        assert nivel == "exito"
        assert "Envío simulado" in texto
        assert mail.outbox == []

    def test_sin_convenio_sigue_sin_permitirse(self, publicada, estudiante):
        with pytest.raises(services.SolicitudNoPermitida):
            solicitar(estudiante, publicada)
