"""API del panel del equipo: solicitudes de información (Bloque 17)."""
import json
from datetime import date, timedelta

import pytest

from django.contrib.auth.models import Permission
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio
from apps.interacciones import services
from apps.interacciones.models import Lead, MensajeLead

pytestmark = pytest.mark.django_db

URL = reverse("api:administracion:leads")
URL_REENVIAR = reverse("api:administracion:reenviar-leads")
URL_ADMIN = reverse("admin:interacciones_lead_changelist")
CONSULTA = "¿Hay cupo para el turno noche?"
Estado = Lead.Estado


def url_detalle(pk):
    return reverse("api:administracion:lead", args=[pk])


@pytest.fixture
def equipo(api, administradora):
    """La API con sesión del equipo."""
    api.force_authenticate(administradora)
    return api


@pytest.fixture
def convenio(carrera):
    return Convenio.objects.create(
        instituto=carrera.instituto, tipo=Convenio.Tipo.PILOTO,
        email_contacto="admisiones@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )


@pytest.fixture
def lead(carrera, estudiante, convenio):
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    lead, _ = services.solicitar_informacion(
        estudiante, carrera, consentimiento=True, consulta=CONSULTA
    )
    mail.outbox.clear()
    return lead


def responder_a_los(lead, minutos):
    mensaje = services.responder_como_instituto(lead, "Sí, quedan vacantes.")
    MensajeLead.objects.filter(pk=mensaje.pk).update(
        creado_en=lead.consentimiento_en + timedelta(minutes=minutos)
    )


# ---------------------------------------------------------------------
# Acceso
# ---------------------------------------------------------------------
def _codigos(api, lead):
    return {
        api.get(URL).status_code,
        api.get(url_detalle(lead.pk)).status_code,
        api.post(URL_REENVIAR, {"leads": [lead.pk]}, format="json")
        .status_code,
    }


def test_solo_equipo(api, estudiante, lead):
    Lead.objects.update(estado=Estado.ERROR_ENVIO)
    assert _codigos(api, lead) == {401}
    api.force_authenticate(estudiante)
    assert _codigos(api, lead) == {403}
    assert not mail.outbox


def test_mismo_permiso_que_el_admin(api, client, django_user_model, lead):
    """Ser del equipo no alcanza: hace falta ``view_lead``."""
    staff = django_user_model.objects.create_user(
        email="staff@estuguia.example", password="clave-segura-123",
        nombre="Staff", declara_mayor_18=True, is_staff=True,
    )
    api.force_authenticate(staff)
    client.force_login(staff)
    assert _codigos(api, lead) == {403}
    assert "permiso" in api.get(URL).json()["detail"]
    assert client.get(URL_ADMIN).status_code == 403

    staff.user_permissions.add(Permission.objects.get(codename="view_lead"))
    staff = django_user_model.objects.get(pk=staff.pk)
    api.force_authenticate(staff)
    client.force_login(staff)
    assert _codigos(api, lead) == {200}
    assert client.get(URL_ADMIN).status_code == 200


# ---------------------------------------------------------------------
# Lista
# ---------------------------------------------------------------------
def test_vacia(equipo):
    datos = equipo.get(URL).json()
    assert (datos["total"], datos["pagina"], datos["paginas"]) == (0, 1, 1)
    assert (datos["estado"], datos["orden"], datos["leads"]) == (
        "", "recientes", []
    )
    assert [(e["valor"], e["etiqueta"]) for e in datos["estados"]] == [
        ("", "Todas"), *Estado.choices
    ]


def test_datos_de_una_solicitud(equipo, lead):
    responder_a_los(lead, 200)
    dato, = equipo.get(URL).json()["leads"]
    assert dato.pop("consentimiento_en") and dato.pop("ultima_actividad")
    assert dato == {
        "id": lead.pk,
        "estudiante": lead.usuario.nombre,
        "email": lead.usuario.email,
        "carrera": lead.carrera.nombre,
        "instituto": lead.carrera.instituto.nombre,
        "estado": "en_conversacion",
        "estado_nombre": "En conversación",
        "cantidad_mensajes": 2,
        "primera_respuesta": "3 h 20 min",
        "se_puede_reenviar": False,
    }


@pytest.mark.parametrize("filtro", ["", *Estado.values])
def test_estados_como_el_admin(equipo, cliente_admin, carrera, estudiante,
                               filtro):
    for estado in Estado.values:
        Lead.objects.create(
            usuario=estudiante, carrera=carrera, estado=estado
        )
    datos = equipo.get(URL, {"estado": filtro}).json()
    admin = cliente_admin.get(
        URL_ADMIN, {"estado__exact": filtro} if filtro else {}
    )
    ids = [lead["id"] for lead in datos["leads"]]
    assert ids and ids == [
        lead.pk for lead in admin.context["cl"].result_list
    ]
    for dato in datos["leads"]:
        assert dato["se_puede_reenviar"] == (
            dato["estado"] in services.ESTADOS_A_ENVIAR
        )


@pytest.mark.parametrize("texto, hay", [
    ("analista", True), ("instituto prueba", True), ("ESTUDIANTE@", True),
    ("analista inexistente", False), (CONSULTA, False),
])
def test_busqueda_como_el_admin(equipo, cliente_admin, lead, texto, hay):
    datos = equipo.get(URL, {"q": texto}).json()
    admin = cliente_admin.get(URL_ADMIN, {"q": texto})
    assert datos["total"] == int(hay)
    assert datos["total"] == len(admin.context["cl"].result_list)


def test_ordenes_y_paginas(equipo, carrera, estudiante):
    ahora = timezone.now()
    leads = [
        Lead.objects.create(
            usuario=estudiante, carrera=carrera,
            consentimiento_en=ahora - timedelta(days=dias),
        ).pk
        for dias in range(26)
    ]
    MensajeLead.objects.create(
        lead_id=leads[-1], remitente_tipo="estudiante", cuerpo="Hola"
    )

    def primero(orden):
        return equipo.get(URL, {"orden": orden}).json()["leads"][0]["id"]

    assert primero("recientes") == primero("nada") == leads[0]
    assert primero("antiguas") == leads[-1]
    assert primero("mensajes") == primero("actividad") == leads[-1]
    datos = equipo.get(URL, {"page": 99}).json()
    assert (datos["pagina"], datos["paginas"], datos["total"]) == (2, 2, 26)
    assert len(datos["leads"]) == 1


# ---------------------------------------------------------------------
# Privacidad
# ---------------------------------------------------------------------
def test_revocada_sin_datos_personales(equipo, lead):
    nombre, correo = lead.usuario.nombre, lead.usuario.email
    services.revocar_consentimiento(lead)
    lista = equipo.get(URL).json()
    detalle = equipo.get(url_detalle(lead.pk)).json()
    for dato in (lista["leads"][0], detalle):
        assert dato["estudiante"] is None and dato["email"] is None
        assert dato["estado"] == "revocado"
        assert nombre not in json.dumps(dato, ensure_ascii=False)
        assert correo not in json.dumps(dato, ensure_ascii=False)
    assert not lista["leads"][0]["se_puede_reenviar"]
    # Tampoco se la encuentra buscando su correo.
    assert equipo.get(URL, {"q": correo}).json()["total"] == 0
    assert equipo.get(URL, {"q": "analista"}).json()["total"] == 1


def test_nunca_manda_los_mensajes(equipo, lead):
    responder_a_los(lead, 5)
    for url in (URL, url_detalle(lead.pk)):
        texto = equipo.get(url).content.decode()
        assert CONSULTA not in texto
        assert "quedan vacantes" not in texto
        assert str(lead.token_acceso) not in texto


# ---------------------------------------------------------------------
# Detalle
# ---------------------------------------------------------------------
def test_detalle_como_el_admin(equipo, cliente_admin, lead):
    responder_a_los(lead, 14)
    services.registrar_apertura_instituto(lead)
    # Lejos de un cambio de unidad, para que el texto no varíe.
    Lead.objects.update(
        token_vence_en=timezone.now() + timedelta(days=10, hours=5)
    )
    datos = equipo.get(url_detalle(lead.pk)).json()
    admin = cliente_admin.get(
        reverse("admin:interacciones_lead_change", args=[lead.pk])
    )
    auditoria = admin.context["auditoria"]

    assert datos["estudiante"] == lead.usuario.nombre
    assert datos["carrera_id"] == lead.carrera_id
    assert datos["instituto_id"] == lead.carrera.instituto_id
    assert datos["primera_respuesta"] == "14 min"
    for clave in ("primera_respuesta", "cantidad_mensajes",
                  "cantidad_estudiante", "cantidad_instituto"):
        assert datos[clave] == auditoria[clave]
    assert datos["enlace_vencido"] is False
    assert datos["enlace_vence_en_texto"] in admin.content.decode()
    assert [
        (e["actor"], e["accion"], e["detalles"], e["tipo"])
        for e in datos["eventos"]
    ] == [
        (e["actor"], e["accion"], e["detalles"], e["tipo"])
        for e in auditoria["eventos"]
    ]


def test_detalle_con_el_enlace_vencido_o_sin_vencimiento(equipo, lead):
    Lead.objects.update(token_vence_en=timezone.now() - timedelta(days=1))
    datos = equipo.get(url_detalle(lead.pk)).json()
    assert datos["enlace_vencido"] is True
    assert datos["enlace_vence_en_texto"] == ""
    Lead.objects.update(token_vence_en=None)
    datos = equipo.get(url_detalle(lead.pk)).json()
    assert datos["enlace_vencido"] is False
    assert datos["enlace_vence_en"] is None


def test_detalle_inexistente(equipo):
    respuesta = equipo.get(url_detalle(999))
    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "Esa solicitud no existe."}


# ---------------------------------------------------------------------
# Reenviar
# ---------------------------------------------------------------------
def _reenviar(api, *ids):
    return api.post(URL_REENVIAR, {"leads": ids}, format="json")


def test_reenviar(equipo, lead, carrera, estudiante):
    Lead.objects.update(estado=Estado.ERROR_ENVIO)
    otro = Lead.objects.create(
        usuario=estudiante, carrera=carrera, estado=Estado.REVOCADO,
        revocado_en=timezone.now(),
    )
    respuesta = _reenviar(equipo, lead.pk, otro.pk, 999)
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "nivel": "exito",
        "texto": "Se enviaron 1 solicitud(es). Las enviadas o revocadas no "
                 "se reenvían.",
    }
    correo, = mail.outbox
    assert correo.to == ["admisiones@instituto.example"]
    lead.refresh_from_db()
    otro.refresh_from_db()
    assert (lead.estado, otro.estado) == (Estado.ENVIADO, Estado.REVOCADO)


def test_reenviar_sin_convenio_no_comparte_datos(equipo, lead, convenio):
    Lead.objects.update(estado=Estado.ERROR_ENVIO)
    convenio.estado = Convenio.Estado.VENCIDO
    convenio.save()
    assert _reenviar(equipo, lead.pk).json()["nivel"] == "aviso"
    assert all(
        "admisiones@instituto.example" not in m.to for m in mail.outbox
    )
    lead.refresh_from_db()
    assert lead.estado == Estado.ERROR_ENVIO


def test_reenviar_una_ya_enviada(equipo, lead):
    assert _reenviar(equipo, lead.pk).json()["nivel"] == "aviso"
    assert not mail.outbox


def test_reenviar_pide_al_menos_una(equipo):
    assert _reenviar(equipo).status_code == 400


def test_mismo_mensaje_que_el_admin(equipo, cliente_admin, lead):
    for estado in (Estado.ERROR_ENVIO, Estado.CERRADO):
        Lead.objects.update(estado=estado)
        api = _reenviar(equipo, lead.pk).json()
        Lead.objects.update(estado=estado)
        admin = cliente_admin.post(
            URL_ADMIN, {"action": "reenviar", "_selected_action": [lead.pk]}
        )
        mensaje = list(admin.wsgi_request._messages)[-1]
        assert api["texto"] == str(mensaje)
        assert mensaje.level_tag == (
            "success" if api["nivel"] == "exito" else "warning"
        )
