"""Comunidad en el sitio: punto rojo y página de notificaciones."""
import pytest

from django.db import connection
from django.urls import reverse

from apps.comunidad import services
from apps.comunidad.models import (
    NotificacionComunidad,
    Publicacion,
    Respuesta,
)

pytestmark = pytest.mark.django_db

LISTA = reverse("web:comunidad_notificaciones")
LEIDAS = reverse("web:comunidad_notificaciones_leidas")
BANDEJA = reverse("web:mis_consultas")
PUNTO = "bg-rose-500"
# Pestaña «Comunidad» de la bandeja con su punto rojo.
PESTANA_CON_PUNTO = 'Comunidad<span class="sr-only">: 1 sin leer'


@pytest.fixture
def notificacion(estudiante, administradora):
    """Alguien respondió una consulta de ``estudiante``."""
    publicacion = Publicacion.objects.create(
        autor=estudiante, tipo="consulta", categoria="cursada",
        relacion="aspirante", titulo="¿Turno noche?", texto="Texto.",
        estado=Publicacion.Estado.PUBLICADA,
    )
    services.responder(
        publicacion, administradora, texto="Sí, hay turno noche.",
        relacion="egresado",
    )
    return NotificacionComunidad.objects.get()


def abrir(notificacion):
    return reverse("web:comunidad_notificacion", args=[notificacion.pk])


def test_punto_en_comunidad_y_en_la_campana(client, notificacion,
                                            estudiante):
    client.force_login(estudiante)
    html = client.get("/").content.decode()
    assert "1 respuesta sin leer" in html
    html = client.get("/comunidad/").content.decode()
    assert "Notificaciones: 1 sin leer" in html


def test_sin_notificaciones_no_hay_punto(client, notificacion,
                                         administradora):
    client.force_login(administradora)
    html = client.get("/comunidad/").content.decode()
    assert "sin leer" not in html
    assert 'aria-label="Notificaciones"' in html


def test_bandeja_separa_institutos_y_comunidad(client, notificacion,
                                               estudiante):
    client.force_login(estudiante)
    html = client.get(BANDEJA).content.decode()
    # «Institutos» por defecto: las conversaciones y el texto de siempre.
    assert "Conversaciones" in html
    assert "Solo vos y el instituto ven cada conversación." in html
    assert PESTANA_CON_PUNTO in html
    assert abrir(notificacion) not in html
    html = client.get(BANDEJA, {"seccion": "comunidad"}).content.decode()
    assert "Agustina respondió" in html
    assert "«¿Turno noche?»" in html and "Sí, hay turno noche." in html
    assert abrir(notificacion) in html
    assert "Marcar todas como leídas" in html
    assert "Conversaciones" not in html
    assert "Elegí una notificación" in html
    assert "Solo vos y el instituto ven cada conversación." in html


def test_la_pagina_aparte_lleva_a_la_bandeja(client, notificacion,
                                             estudiante):
    client.force_login(estudiante)
    respuesta = client.get(LISTA)
    assert respuesta["Location"] == f"{BANDEJA}?seccion=comunidad"


def test_cuenta_institucional_usa_la_pagina_aparte(client,
                                                   django_user_model):
    lector = django_user_model.objects.create_user(
        email="lector@example.com", password="clave-segura-123",
        nombre="Lectora", rol="lector_institucional",
    )
    client.force_login(lector)
    respuesta = client.get(LISTA)
    assert respuesta.status_code == 200
    assert "Todavía no tenés notificaciones." in respuesta.content.decode()


def test_pide_sesion(client, notificacion):
    respuesta = client.get(LISTA)
    assert respuesta.status_code == 302
    assert reverse("web:ingresar") in respuesta["Location"]
    assert client.get(abrir(notificacion)).status_code == 302


def test_abrirla_la_marca_y_lleva_a_la_respuesta(client, notificacion,
                                                 estudiante):
    client.force_login(estudiante)
    respuesta = client.get(abrir(notificacion))
    assert respuesta["Location"] == (
        f"/comunidad/?publicacion={notificacion.publicacion_id}"
        f"#respuesta-{notificacion.respuesta_id}"
    )
    notificacion.refresh_from_db()
    assert notificacion.leida
    html = client.get(respuesta["Location"]).content.decode()
    assert "Estás viendo una publicación de tus notificaciones." in html
    assert "sin leer" not in html


def test_una_ajena_da_404(client, notificacion, administradora):
    client.force_login(administradora)
    assert client.get(abrir(notificacion)).status_code == 404
    notificacion.refresh_from_db()
    assert not notificacion.leida


def test_marcar_todas_vuelve_a_la_bandeja(client, notificacion, estudiante):
    client.force_login(estudiante)
    assert client.get(LEIDAS).status_code == 405
    destino = f"{BANDEJA}?seccion=comunidad"
    respuesta = client.post(LEIDAS, {"next": destino})
    assert respuesta["Location"] == destino
    notificacion.refresh_from_db()
    assert notificacion.leida
    html = client.get(destino).content.decode()
    assert "Marcaste todas como leídas." in html
    assert PESTANA_CON_PUNTO not in html


def test_marcar_todas_no_redirige_afuera(client, notificacion, estudiante):
    client.force_login(estudiante)
    respuesta = client.post(LEIDAS, {"next": "https://otro.example/"})
    assert respuesta["Location"] == LISTA


@pytest.mark.django_db(transaction=True)
def test_sin_la_tabla_las_paginas_siguen_andando(client, estudiante,
                                                 administradora, caplog):
    """Si falta la migración 0007 (como en el deploy del 20/12/2026), el
    punto rojo no tira el sitio: queda en 0 y el error va al log.

    Sin transacción envolvente, como un pedido en producción.
    """
    publicacion = Publicacion.objects.create(
        autor=estudiante, tipo="consulta", categoria="cursada",
        relacion="aspirante", titulo="¿Turno noche?", texto="Texto.",
        estado=Publicacion.Estado.PUBLICADA,
    )
    with connection.schema_editor() as editor:
        editor.delete_model(NotificacionComunidad)
    try:
        client.force_login(estudiante)
        for url in ("/", "/buscar/", "/comunidad/", BANDEJA, "/perfil/"):
            assert client.get(url).status_code == 200, url
        perfil = client.get(reverse("api:perfil:detalle"))
        assert perfil.status_code == 200
        assert perfil.json()["comunidad_sin_leer"] == 0
        assert "No se pudieron contar" in caplog.text
        # Responder sigue andando, aunque no se pueda crear el aviso.
        client.force_login(administradora)
        respuesta = client.post(
            reverse("web:comunidad_responder", args=[publicacion.pk]),
            {"texto": "Otra respuesta.", "relacion": "egresado"},
        )
        assert respuesta.status_code == 302
        assert Respuesta.objects.filter(texto="Otra respuesta.").exists()
    finally:
        with connection.schema_editor() as editor:
            editor.create_model(NotificacionComunidad)
