"""Hilo de consulta entre la persona y el instituto (leads).

Cubre el mensaje inicial, el enlace con token del instituto, el ciclo de
vida (enviado → visto → en conversación → cerrado), el aislamiento entre
estudiantes y el bloqueo tras revocar el consentimiento.
"""
import uuid
from datetime import date, timedelta

import pytest

from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio
from apps.interacciones import services
from apps.interacciones.models import Lead, MensajeLead

pytestmark = pytest.mark.django_db

CONSULTA = "¿Hay cupo para el turno noche?"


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


@pytest.fixture
def otra_estudiante(django_user_model):
    return django_user_model.objects.create_user(
        email="otra@example.com",
        password="clave-segura-123",
        nombre="Sol",
        declara_mayor_18=True,
    )


@pytest.fixture
def lead(publicada, convenio, estudiante):
    lead, _ = services.solicitar_informacion(
        estudiante, publicada, consentimiento=True, consulta=CONSULTA
    )
    mail.outbox.clear()
    return lead


def url_instituto(lead):
    return reverse("web:consulta_instituto", args=[lead.token_acceso])


def url_hilo(lead):
    return reverse("web:mi_consulta", args=[lead.pk])


# ---------------------------------------------------------------------
# Mensaje inicial y correo al instituto
# ---------------------------------------------------------------------
class MensajeInicialTests:
    def test_la_consulta_queda_como_primer_mensaje(
        self, publicada, convenio, estudiante
    ):
        lead, creado = services.solicitar_informacion(
            estudiante, publicada, consentimiento=True,
            consulta=f"  {CONSULTA}  ",
        )

        assert creado
        mensaje = MensajeLead.objects.get(lead=lead)
        assert mensaje.remitente_tipo == MensajeLead.Remitente.ESTUDIANTE
        assert mensaje.cuerpo == CONSULTA
        assert mensaje.leido_en is None

    def test_sin_consulta_no_crea_mensajes(
        self, publicada, convenio, estudiante
    ):
        lead, _ = services.solicitar_informacion(
            estudiante, publicada, consentimiento=True
        )
        assert not lead.mensajes.exists()

    def test_consulta_demasiado_larga_no_crea_el_lead(
        self, publicada, convenio, estudiante
    ):
        with pytest.raises(services.SolicitudNoPermitida):
            services.solicitar_informacion(
                estudiante, publicada, consentimiento=True,
                consulta="x" * (services.LARGO_MAXIMO_MENSAJE + 1),
            )
        assert not Lead.objects.exists()

    def test_el_correo_lleva_la_consulta_y_el_enlace(
        self, publicada, convenio, estudiante
    ):
        lead, _ = services.solicitar_informacion(
            estudiante, publicada, consentimiento=True, consulta=CONSULTA
        )
        cuerpo = mail.outbox[0].body
        assert CONSULTA in cuerpo
        assert f"/interacciones/consulta/{lead.token_acceso}/" in cuerpo
        assert lead.token_vence_en > timezone.now()

    def test_cada_lead_tiene_su_propio_token(
        self, publicada, convenio, estudiante, otra_estudiante
    ):
        uno, _ = services.solicitar_informacion(
            estudiante, publicada, consentimiento=True
        )
        otro, _ = services.solicitar_informacion(
            otra_estudiante, publicada, consentimiento=True
        )
        assert uno.token_acceso != otro.token_acceso

    def test_desde_la_ficha_se_envia_la_consulta(
        self, client, publicada, convenio, estudiante
    ):
        client.force_login(estudiante)
        client.post(
            reverse("web:solicitar_informacion", args=[publicada.pk]),
            {"consentimiento": "1", "consulta": CONSULTA},
        )
        assert MensajeLead.objects.get().cuerpo == CONSULTA


# ---------------------------------------------------------------------
# Enlace del instituto y ciclo de vida
# ---------------------------------------------------------------------
class EnlaceInstitutoTests:
    def test_primera_apertura_pasa_a_visto(self, client, lead):
        assert lead.estado == Lead.Estado.ENVIADO

        respuesta = client.get(url_instituto(lead))

        assert respuesta.status_code == 200
        assert respuesta["Cache-Control"] == "no-store"
        contenido = respuesta.content.decode()
        assert lead.usuario.email in contenido
        assert CONSULTA in contenido
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.VISTO
        assert lead.visto_en is not None
        # El instituto leyó la consulta inicial.
        assert lead.mensajes.get().leido_en is not None

    def test_la_fecha_de_apertura_no_se_pisa(self, client, lead):
        client.get(url_instituto(lead))
        lead.refresh_from_db()
        primera = lead.visto_en

        client.get(url_instituto(lead))

        lead.refresh_from_db()
        assert lead.visto_en == primera

    def test_responder_pasa_a_en_conversacion_y_avisa(self, client, lead):
        client.get(url_instituto(lead))

        respuesta = client.post(
            url_instituto(lead), {"cuerpo": "Sí, quedan 5 vacantes."}
        )

        assert respuesta.status_code == 302
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.EN_CONVERSACION
        ultimo = lead.mensajes.last()
        assert ultimo.remitente_tipo == MensajeLead.Remitente.INSTITUTO
        assert ultimo.cuerpo == "Sí, quedan 5 vacantes."
        assert len(mail.outbox) == 1
        aviso = mail.outbox[0]
        assert aviso.to == [lead.usuario.email]
        assert url_hilo(lead) in aviso.body

    def test_responder_sin_abrir_antes_tambien_marca_visto(
        self, client, lead
    ):
        client.post(url_instituto(lead), {"cuerpo": "Hola"})
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.EN_CONVERSACION
        assert lead.visto_en is not None

    def test_respuesta_vacia_no_se_guarda(self, client, lead):
        respuesta = client.post(url_instituto(lead), {"cuerpo": "   "})
        assert respuesta.status_code == 400
        assert lead.mensajes.count() == 1

    def test_token_inexistente_da_404(self, client, lead):
        respuesta = client.get(
            reverse("web:consulta_instituto", args=[uuid.uuid4()])
        )
        assert respuesta.status_code == 404

    def test_token_vencido_no_muestra_datos(self, client, lead):
        Lead.objects.filter(pk=lead.pk).update(
            token_vence_en=timezone.now() - timedelta(minutes=1)
        )
        respuesta = client.get(url_instituto(lead))
        assert respuesta.status_code == 410
        assert lead.usuario.email not in respuesta.content.decode()
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.ENVIADO

    def test_lead_no_entregado_no_se_puede_ver(self, client, lead):
        Lead.objects.filter(pk=lead.pk).update(
            estado=Lead.Estado.ERROR_ENVIO
        )
        respuesta = client.get(url_instituto(lead))
        assert respuesta.status_code == 410

    def test_la_persona_responde_y_se_renueva_el_enlace(
        self, client, lead
    ):
        Lead.objects.filter(pk=lead.pk).update(
            token_vence_en=timezone.now() + timedelta(days=1)
        )
        client.force_login(lead.usuario)

        respuesta = client.post(url_hilo(lead), {"cuerpo": "¡Gracias!"})

        assert respuesta.status_code == 302
        lead.refresh_from_db()
        assert lead.mensajes.count() == 2
        assert lead.token_vence_en > timezone.now() + timedelta(days=30)
        aviso = mail.outbox[0]
        assert aviso.to == ["admisiones@instituto.example"]
        assert url_instituto(lead) in aviso.body

    def test_cerrar_bloquea_el_hilo_para_ambos(self, client, lead):
        client.force_login(lead.usuario)
        client.post(reverse("web:cerrar_consulta", args=[lead.pk]))

        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.CERRADO
        assert lead.cerrado_en is not None
        assert client.post(
            url_hilo(lead), {"cuerpo": "otra"}
        ).status_code == 400
        client.logout()
        # El instituto todavía ve el historial, pero no puede responder.
        assert client.get(url_instituto(lead)).status_code == 200
        assert client.post(
            url_instituto(lead), {"cuerpo": "hola"}
        ).status_code == 400
        assert lead.mensajes.count() == 1


# ---------------------------------------------------------------------
# Bandeja de la persona y aislamiento
# ---------------------------------------------------------------------
class MisConsultasTests:
    def test_requiere_sesion(self, client, lead):
        respuesta = client.get(reverse("web:mis_consultas"))
        assert respuesta.status_code == 302
        assert reverse("web:ingresar") in respuesta.url

    def test_lista_solo_las_propias(
        self, client, lead, publicada, otra_estudiante
    ):
        ajeno, _ = services.solicitar_informacion(
            otra_estudiante, publicada, consentimiento=True
        )
        client.force_login(lead.usuario)

        respuesta = client.get(reverse("web:mis_consultas"))

        assert respuesta.status_code == 200
        assert list(respuesta.context["consultas"]) == [lead]
        assert ajeno not in respuesta.context["consultas"]

    def test_no_puede_ver_ni_escribir_en_un_hilo_ajeno(
        self, client, lead, otra_estudiante
    ):
        client.force_login(otra_estudiante)

        assert client.get(url_hilo(lead)).status_code == 404
        assert client.post(
            url_hilo(lead), {"cuerpo": "intruso"}
        ).status_code == 404
        assert client.post(
            reverse("web:cerrar_consulta", args=[lead.pk])
        ).status_code == 404
        assert lead.mensajes.count() == 1
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.ENVIADO

    def test_el_servicio_rechaza_a_otra_persona(self, lead, otra_estudiante):
        with pytest.raises(services.MensajeNoPermitido):
            services.enviar_mensaje_estudiante(
                lead, otra_estudiante, "intruso"
            )

    def test_abrir_el_hilo_marca_leidas_las_respuestas(self, client, lead):
        services.responder_como_instituto(lead, "Respuesta")
        assert services.consultas_sin_leer(lead.usuario) == 1
        client.force_login(lead.usuario)

        respuesta = client.get(url_hilo(lead))

        assert respuesta.status_code == 200
        assert "Respuesta" in respuesta.content.decode()
        assert services.consultas_sin_leer(lead.usuario) == 0


# ---------------------------------------------------------------------
# Revocación del consentimiento
# ---------------------------------------------------------------------
class RevocacionTests:
    def test_bloquea_mensajes_de_la_persona(self, client, lead):
        services.revocar_consentimiento(lead)
        client.force_login(lead.usuario)

        respuesta = client.post(url_hilo(lead), {"cuerpo": "hola"})

        assert respuesta.status_code == 400
        assert lead.mensajes.count() == 1
        with pytest.raises(services.MensajeNoPermitido):
            services.enviar_mensaje_estudiante(lead, lead.usuario, "hola")

    def test_el_enlace_del_instituto_deja_de_mostrar_datos(
        self, client, lead
    ):
        services.revocar_consentimiento(lead)

        respuesta = client.get(url_instituto(lead))
        contenido = respuesta.content.decode()

        assert respuesta.status_code == 410
        assert lead.usuario.email not in contenido
        assert CONSULTA not in contenido
        assert client.post(
            url_instituto(lead), {"cuerpo": "hola"}
        ).status_code == 410
        with pytest.raises(services.MensajeNoPermitido):
            services.responder_como_instituto(lead, "hola")
        assert lead.mensajes.count() == 1

    def test_revocar_en_conversacion_avisa_al_instituto(self, lead):
        services.responder_como_instituto(lead, "Hola")
        mail.outbox.clear()

        assert services.revocar_consentimiento(lead)

        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.REVOCADO
        assert mail.outbox[0].to == ["admisiones@instituto.example"]
        assert "revoc" in mail.outbox[0].subject.lower()


# ---------------------------------------------------------------------
# Auditoría en el admin
# ---------------------------------------------------------------------
class AdminTests:
    def test_listado_con_metricas_del_hilo(self, cliente_admin, lead):
        services.responder_como_instituto(lead, "Respuesta")

        respuesta = cliente_admin.get(
            reverse("admin:interacciones_lead_changelist")
        )

        assert respuesta.status_code == 200
        fila = respuesta.context["cl"].result_list[0]
        assert fila.cantidad_mensajes == 2
        assert fila.primera_respuesta_en is not None

    def test_detalle_no_muestra_el_texto_de_los_mensajes(
        self, cliente_admin, lead
    ):
        respuesta = cliente_admin.get(
            reverse("admin:interacciones_lead_change", args=[lead.pk])
        )
        assert respuesta.status_code == 200
        html = respuesta.content.decode()
        assert CONSULTA not in html
        assert "Consulta inicial enviada" in html
