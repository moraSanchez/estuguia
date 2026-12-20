"""Pestaña Solicitudes del panel del equipo: conteo y seguimiento de leads."""
from datetime import date, timedelta

import pytest

from django.contrib.auth.models import Permission
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio
from apps.interacciones import auditoria, services
from apps.interacciones.models import Lead, MensajeLead

pytestmark = pytest.mark.django_db

URL = reverse("web:panel_solicitudes")
CONSULTA = "¿Hay cupo para el turno noche?"
Estado = Lead.Estado


@pytest.fixture
def lead(carrera, estudiante):
    Convenio.objects.create(
        instituto=carrera.instituto, tipo=Convenio.Tipo.PILOTO,
        email_contacto="admisiones@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    lead, _ = services.solicitar_informacion(
        estudiante, carrera, consentimiento=True, consulta=CONSULTA
    )
    mail.outbox.clear()
    return lead


def url_detalle(pk):
    return reverse("web:panel_solicitud", args=[pk])


def _staff(django_user_model, *permisos):
    staff = django_user_model.objects.create_user(
        email="staff@estuguia.example", password="clave-segura-123",
        nombre="Staff", declara_mayor_18=True, is_staff=True,
    )
    for codigo in permisos:
        staff.user_permissions.add(Permission.objects.get(codename=codigo))
    return staff


# ---------------------------------------------------------------------
# Acceso
# ---------------------------------------------------------------------
def test_solo_equipo(client, estudiante):
    assert client.get(URL).status_code == 302
    client.force_login(estudiante)
    assert client.get(URL).url == reverse("web:inicio")


def test_pide_el_mismo_permiso_que_el_admin(client, django_user_model, lead):
    client.force_login(_staff(django_user_model))

    respuesta = client.get(URL)
    assert respuesta.url == reverse("web:panel")
    # Sin permiso, la pestaña no aparece en el panel.
    assert URL not in client.get(reverse("web:panel")).content.decode()


def test_con_permiso_ve_la_pestana_y_la_lista(
    client, django_user_model, lead
):
    client.force_login(_staff(django_user_model, "view_lead"))

    assert URL in client.get(reverse("web:panel")).content.decode()
    respuesta = client.get(URL)
    assert respuesta.status_code == 200
    assert list(respuesta.context["pagina"]) == [lead]


# ---------------------------------------------------------------------
# Resumen y lista
# ---------------------------------------------------------------------
def test_vacia(cliente_admin):
    respuesta = cliente_admin.get(URL)

    assert respuesta.status_code == 200
    assert respuesta.context["resumen"]["total"] == 0
    assert respuesta.context["por_instituto"] == []
    assert "Todavía no se generó ninguna solicitud" in (
        respuesta.content.decode()
    )


def test_resumen_y_por_instituto(cliente_admin, lead):
    respuesta = cliente_admin.get(URL)

    resumen = respuesta.context["resumen"]
    assert (resumen["total"], resumen["recientes"], resumen["institutos"]) \
        == (1, 1, 1)
    assert (
        resumen["sin_respuesta"], resumen["en_conversacion"],
        resumen["sin_enviar"],
    ) == (1, 0, 0)
    fila, = respuesta.context["por_instituto"]
    assert fila["carrera__instituto__nombre"] == lead.carrera.instituto.nombre
    assert (fila["total"], fila["sin_respuesta"]) == (1, 1)

    html = respuesta.content.decode()
    assert lead.usuario.email in html
    assert lead.carrera.nombre in html
    assert url_detalle(lead.pk) in html
    assert "Ver más" in html
    assert "/admin/" not in html
    # Solo metadatos: nunca el texto de los mensajes.
    assert CONSULTA not in html


def test_respuesta_y_error_de_envio(cliente_admin, lead):
    mensaje = services.responder_como_instituto(lead, "Sí, quedan vacantes.")
    MensajeLead.objects.filter(pk=mensaje.pk).update(
        creado_en=lead.consentimiento_en + timedelta(minutes=200)
    )

    respuesta = cliente_admin.get(URL)
    assert respuesta.context["resumen"]["en_conversacion"] == 1
    assert respuesta.context["resumen"]["sin_respuesta"] == 0
    fila, = respuesta.context["pagina"]
    assert fila.primera_respuesta == auditoria.duracion(timedelta(minutes=200))

    Lead.objects.update(estado=Estado.ERROR_ENVIO)
    assert cliente_admin.get(URL).context["resumen"]["sin_enviar"] == 1


def test_filtro_por_estado_y_busqueda(cliente_admin, lead):
    def ids(**parametros):
        pagina = cliente_admin.get(URL, parametros).context["pagina"]
        return [item.pk for item in pagina]

    assert ids(estado=Estado.ENVIADO) == [lead.pk]
    assert ids(estado=Estado.CERRADO) == []
    assert ids(q=lead.carrera.instituto.nombre) == [lead.pk]
    assert ids(q="no-existe") == []


def test_revocado_oculta_los_datos_personales(cliente_admin, lead):
    services.revocar_consentimiento(lead)

    html = cliente_admin.get(URL).content.decode()
    assert lead.usuario.email not in html
    assert "Datos ocultos (consentimiento revocado)" in html


# ---------------------------------------------------------------------
# Detalle («Ver más»)
# ---------------------------------------------------------------------
def test_detalle_pide_el_permiso(client, django_user_model, estudiante, lead):
    assert client.get(url_detalle(lead.pk)).status_code == 302
    client.force_login(estudiante)
    assert client.get(url_detalle(lead.pk)).url == reverse("web:inicio")
    client.force_login(_staff(django_user_model))
    assert client.get(url_detalle(lead.pk)).url == reverse("web:panel")


def test_detalle_inexistente(cliente_admin):
    assert cliente_admin.get(url_detalle(999999)).status_code == 404


def test_detalle_apertura_cierre_e_historial(cliente_admin, lead):
    services.responder_como_instituto(lead, "Sí, quedan vacantes.")

    respuesta = cliente_admin.get(url_detalle(lead.pk))

    assert respuesta.status_code == 200
    html = respuesta.content.decode()
    for titulo in ("Apertura", "Estado de cierre", "Historial de actividad"):
        assert titulo in html
    assert lead.usuario.email in html
    assert "Solicitud de información con consentimiento" in html
    assert "Respuesta enviada por el instituto" in html
    assert "Abierta" in html
    # Solo metadatos: ni la consulta ni la respuesta.
    assert CONSULTA not in html
    assert "quedan vacantes" not in html


def test_detalle_vuelve_a_la_lista_filtrada(cliente_admin, lead):
    volver = f"{URL}?estado=enviado"
    respuesta = cliente_admin.get(url_detalle(lead.pk), {"next": volver})
    assert respuesta.context["volver"] == volver
    otro_sitio = cliente_admin.get(
        url_detalle(lead.pk), {"next": "https://otro.example/"}
    )
    assert otro_sitio.context["volver"] == URL


def test_detalle_revocado_oculta_los_datos(cliente_admin, lead):
    services.revocar_consentimiento(lead)

    html = cliente_admin.get(url_detalle(lead.pk)).content.decode()
    assert lead.usuario.email not in html
    assert "Datos ocultos (consentimiento revocado)" in html
    assert "Consentimiento revocado" in html
