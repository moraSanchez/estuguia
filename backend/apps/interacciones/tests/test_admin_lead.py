"""Detalle del lead en el admin: resumen, hitos y conversación.

Es de solo lectura: no se crea, no se edita y no se borra.
"""
from datetime import date, timedelta

import pytest

from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio
from apps.interacciones import services
from apps.interacciones.models import Lead, MensajeLead

pytestmark = pytest.mark.django_db

CONSULTA = "¿Hay cupo para el turno noche?"
PLANTILLA = "admin/interacciones/lead/change_form.html"


@pytest.fixture
def lead(carrera, estudiante):
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    Convenio.objects.create(
        instituto=carrera.instituto, tipo=Convenio.Tipo.PILOTO,
        email_contacto="admisiones@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )
    lead, _ = services.solicitar_informacion(
        estudiante, carrera, consentimiento=True, consulta=CONSULTA
    )
    return lead


def url_detalle(lead):
    return reverse("admin:interacciones_lead_change", args=[lead.pk])


def responder_a_los(lead, minutos, texto="Sí, quedan vacantes."):
    mensaje = services.responder_como_instituto(lead, texto)
    MensajeLead.objects.filter(pk=mensaje.pk).update(
        creado_en=lead.consentimiento_en + timedelta(minutes=minutos)
    )
    return mensaje


class DetalleLeadAdminTests:
    def test_carga_con_la_plantilla_propia(self, cliente_admin, lead):
        respuesta = cliente_admin.get(url_detalle(lead))

        assert respuesta.status_code == 200
        assert PLANTILLA in [t.name for t in respuesta.templates]
        assert respuesta.context["auditoria"]["lead"] == lead

    def test_resumen_del_lead(self, cliente_admin, lead):
        html = cliente_admin.get(url_detalle(lead)).content.decode()

        assert lead.usuario.nombre in html
        assert f'href="mailto:{lead.usuario.email}"' in html
        assert f'data-eg-copiar="{lead.usuario.email}"' in html
        assert lead.carrera.nombre in html
        assert lead.carrera.instituto.nombre in html
        assert reverse(
            "admin:catalogo_carrera_change", args=[lead.carrera.pk]
        ) in html
        assert reverse(
            "admin:catalogo_instituto_change",
            args=[lead.carrera.instituto.pk],
        ) in html
        assert 'data-eg-estado="enviado"' in html
        assert "eg-lead-pill--enviado" in html
        assert "Sin responder" in html
        # Sin el subtítulo crudo «Lead <correo> → <carrera> (<estado>)»,
        # ni en la página ni en la pestaña del navegador.
        assert str(lead) not in html
        assert "Solicitud de información #" in html

    def test_tiempo_de_primera_respuesta(self, cliente_admin, lead):
        responder_a_los(lead, 14)

        respuesta = cliente_admin.get(url_detalle(lead))
        html = respuesta.content.decode()

        assert respuesta.context["auditoria"]["primera_respuesta"] == (
            "14 min"
        )
        assert "14 min" in html
        assert "Sin responder" not in html
        assert 'data-eg-estado="en_conversacion"' in html

    def test_hitos_de_auditoria(self, cliente_admin, lead):
        cliente_admin.get(
            reverse("web:consulta_instituto", args=[lead.token_acceso])
        )
        html = cliente_admin.get(url_detalle(lead)).content.decode()

        for titulo in (
            "Consentimiento", "Primera apertura", "Estado / cierre",
            "Vencimiento del enlace",
        ):
            assert titulo in html
        assert html.count('class="eg-lead-hito ') == 4
        # Tarjetas, no listas numeradas.
        assert "<ol" not in html.split('class="eg-lead"')[1]
        assert "Todavía no" not in html
        assert "Ley 25.326" not in html

    def test_revocacion_con_alerta(self, cliente_admin, lead):
        services.revocar_consentimiento(lead)

        html = cliente_admin.get(url_detalle(lead)).content.decode()

        # Datos personales ocultos; la línea de tiempo sigue completa.
        assert lead.usuario.nombre not in html
        assert lead.usuario.email not in html
        assert "Datos ocultos" in html
        assert "Consulta inicial enviada" in html
        assert "Consentimiento revocado" in html

        assert "Consentimiento revocado" in html
        assert "eg-lead-hito--alerta" in html
        assert "Ley 25.326" in html
        assert 'data-eg-estado="revocado"' in html
        # Revocar vence el enlace en el mismo momento.
        assert "Vencido" in html

    def test_historial_solo_con_metadatos(self, cliente_admin, lead):
        mensaje = responder_a_los(lead, 30)
        services.enviar_mensaje_estudiante(lead, lead.usuario, "¡Gracias!")

        respuesta = cliente_admin.get(url_detalle(lead))
        html = respuesta.content.decode()

        # Ningún texto de la conversación llega a la página ni al contexto.
        assert CONSULTA not in html
        assert "Sí, quedan vacantes." not in html
        assert "¡Gracias!" not in html
        assert "mensajes" not in respuesta.context["auditoria"]
        assert "eg-lead-mensaje" not in html
        # Sí, la línea de tiempo con acción, actor, largo y lectura.
        assert "Historial de actividad" in html
        assert "Solo metadatos" in html
        for accion in (
            "Solicitud de información con consentimiento",
            "Consulta inicial enviada",
            "Respuesta enviada por el instituto",
            "Réplica enviada por el estudiante",
        ):
            assert accion in html
        assert f"{len(CONSULTA)} caracteres" in html
        assert f"{len(mensaje.cuerpo)} caracteres" in html
        assert "Leído el" in html
        assert "No leído" in html
        # Solicitud, consulta inicial, vista, respuesta y réplica.
        assert html.count("data-eg-evento") == 5
        assert "mensajes-TOTAL_FORMS" not in html

    def test_eventos_en_orden_cronologico(self, cliente_admin, lead):
        cliente_admin.get(
            reverse("web:consulta_instituto", args=[lead.token_acceso])
        )
        services.responder_como_instituto(lead, "Hola")
        services.cerrar_consulta(lead, lead.usuario)

        eventos = cliente_admin.get(
            url_detalle(lead)
        ).context["auditoria"]["eventos"]

        fechas = [e["fecha"] for e in eventos]
        assert fechas == sorted(fechas)
        acciones = [e["accion"] for e in eventos]
        assert "Consulta vista por el instituto" in acciones
        assert acciones[-1] == "Consulta cerrada"

    def test_migas_sin_boton_historial(self, cliente_admin, lead):
        html = cliente_admin.get(url_detalle(lead)).content.decode()

        assert 'class="breadcrumbs"' in html
        assert reverse("admin:interacciones_lead_changelist") in html
        assert f"Solicitud #{lead.pk}" in html
        assert 'class="historylink"' not in html
        assert reverse(
            "admin:interacciones_lead_history", args=[lead.pk]
        ) not in html


class EstilosYMarcoLeadAdminTests:
    def test_carga_los_estilos_del_admin_versionados(
        self, cliente_admin, lead
    ):
        html = cliente_admin.get(url_detalle(lead)).content.decode()
        # Hojas del admin de Django y la de EstuGuia (con versión para
        # que el navegador no use una copia vieja en caché).
        assert "admin/css/base.css" in html
        assert "admin/css/forms.css" in html
        assert "admin/css/estuguia_admin.css?v=" in html
        assert "admin/js/lead_auditoria.js" in html

    def test_conserva_barra_superior_y_pie(self, cliente_admin, lead):
        html = cliente_admin.get(url_detalle(lead)).content.decode()
        assert 'class="eg-marca"' in html
        assert 'id="user-tools"' in html
        assert 'class="eg-pie"' in html

    def test_sin_barra_inferior_con_cerrar(self, cliente_admin, lead):
        html = cliente_admin.get(url_detalle(lead)).content.decode()
        assert 'class="submit-row"' not in html
        assert "closelink" not in html


class ListadoLeadAdminTests:
    def test_listado_oculta_al_estudiante_si_revoco(
        self, cliente_admin, lead
    ):
        listado = reverse("admin:interacciones_lead_changelist")
        assert lead.usuario.email in cliente_admin.get(
            listado
        ).content.decode()

        services.revocar_consentimiento(lead)

        html = cliente_admin.get(listado).content.decode()
        assert lead.usuario.email not in html
        assert "Datos ocultos (consentimiento revocado)" in html
        assert lead.usuario.nombre not in html

    def test_el_texto_del_lead_no_tiene_datos_personales(self, lead):
        texto = str(lead)
        assert lead.usuario.email not in texto
        assert lead.usuario.nombre not in texto
        assert f"#{lead.pk}" in texto


class SoloLecturaLeadAdminTests:
    def test_post_al_detalle_se_bloquea(self, cliente_admin, lead):
        respuesta = cliente_admin.post(
            url_detalle(lead), {"estado": Lead.Estado.CERRADO}
        )

        assert respuesta.status_code == 403
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.ENVIADO

    def test_no_se_puede_borrar_ni_agregar(self, cliente_admin, lead):
        borrar = reverse("admin:interacciones_lead_delete", args=[lead.pk])
        assert cliente_admin.get(borrar).status_code == 403
        assert cliente_admin.post(borrar, {"post": "yes"}).status_code == 403
        assert cliente_admin.get(
            reverse("admin:interacciones_lead_add")
        ).status_code == 403
        assert Lead.objects.filter(pk=lead.pk).exists()
        assert lead.mensajes.count() == 1

    def test_sin_botones_de_guardar_ni_borrar(self, cliente_admin, lead):
        html = cliente_admin.get(url_detalle(lead)).content.decode()
        assert 'name="_save"' not in html
        assert 'name="_continue"' not in html
        assert reverse(
            "admin:interacciones_lead_delete", args=[lead.pk]
        ) not in html

    def test_estudiante_no_entra(self, client, estudiante, lead):
        client.force_login(estudiante)
        respuesta = client.get(url_detalle(lead))
        assert respuesta.status_code == 302
        assert reverse("admin:login") in respuesta.url
