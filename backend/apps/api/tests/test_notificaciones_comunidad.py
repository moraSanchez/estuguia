"""API: notificaciones de la comunidad para la app."""
import pytest

from django.urls import reverse

from apps.comunidad import services
from apps.comunidad.models import NotificacionComunidad, Publicacion

pytestmark = pytest.mark.django_db

LISTA = reverse("api:comunidad:notificaciones")
SIN_LEER = reverse("api:comunidad:notificaciones_sin_leer")
LEIDAS = reverse("api:comunidad:notificaciones_leidas")
PERFIL = reverse("api:perfil:detalle")


def leida(pk):
    return reverse("api:comunidad:notificacion_leida", args=[pk])


@pytest.fixture
def notificacion(estudiante, administradora):
    publicacion = Publicacion.objects.create(
        autor=estudiante, tipo="consulta", categoria="cursada",
        relacion="aspirante", titulo="¿Turno noche?", texto="Texto.",
        estado=Publicacion.Estado.PUBLICADA,
    )
    services.responder(
        publicacion, administradora, texto="Sí, " + "hay turno noche. " * 12,
        relacion="egresado",
    )
    return NotificacionComunidad.objects.get()


def test_pide_sesion(api, notificacion):
    for url in (LISTA, SIN_LEER):
        assert api.get(url).status_code == 401
    for url in (LEIDAS, leida(notificacion.pk)):
        assert api.post(url).status_code == 401


def test_lista_y_contador(api, notificacion, estudiante):
    api.force_authenticate(estudiante)
    datos = api.get(LISTA).json()
    assert datos["count"] == 1
    item = datos["results"][0]
    assert item["id"] == notificacion.pk
    assert item["publicacion_id"] == notificacion.publicacion_id
    assert item["publicacion_titulo"] == "¿Turno noche?"
    assert item["respuesta_id"] == notificacion.respuesta_id
    assert item["actor"] == "Agustina"
    assert item["leida"] is False
    assert len(item["extracto"]) == 120 and item["extracto"].endswith("…")
    assert api.get(SIN_LEER).json() == {"sin_leer": 1}
    assert api.get(PERFIL).json()["comunidad_sin_leer"] == 1


def test_cada_uno_ve_solo_las_suyas(api, notificacion, administradora):
    api.force_authenticate(administradora)
    assert api.get(LISTA).json()["count"] == 0
    assert api.get(SIN_LEER).json() == {"sin_leer": 0}
    assert api.post(leida(notificacion.pk)).status_code == 404
    notificacion.refresh_from_db()
    assert not notificacion.leida
    assert api.post(LEIDAS).json() == {"sin_leer": 0}
    notificacion.refresh_from_db()
    assert not notificacion.leida


def test_marcar_una(api, notificacion, estudiante):
    api.force_authenticate(estudiante)
    respuesta = api.post(leida(notificacion.pk))
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "publicacion_id": notificacion.publicacion_id, "sin_leer": 0,
    }
    assert api.get(LISTA).json()["results"][0]["leida"] is True
    assert api.get(PERFIL).json()["comunidad_sin_leer"] == 0


def test_marcar_todas(api, notificacion, estudiante):
    api.force_authenticate(estudiante)
    assert api.post(LEIDAS).json() == {"sin_leer": 0}
    notificacion.refresh_from_db()
    assert notificacion.leida


def test_responder_desde_la_app_avisa(api, notificacion, estudiante,
                                      administradora):
    """La app usa el mismo servicio que el sitio."""
    api.force_authenticate(administradora)
    url = reverse(
        "api:comunidad:respuestas", args=[notificacion.publicacion_id]
    )
    respuesta = api.post(
        url, {"texto": "Otra respuesta.", "relacion": "egresado"},
        format="json",
    )
    assert respuesta.status_code == 201
    api.force_authenticate(estudiante)
    assert api.get(SIN_LEER).json() == {"sin_leer": 2}


def test_filtrar_una_publicacion(api, notificacion, estudiante):
    Publicacion.objects.create(
        autor=estudiante, tipo="consulta", categoria="cursada",
        relacion="aspirante", titulo="Otra", texto="Texto.",
        estado=Publicacion.Estado.PUBLICADA,
    )
    lista = reverse("api:comunidad:publicaciones")
    assert api.get(lista).json()["count"] == 2
    datos = api.get(
        lista, {"publicacion": notificacion.publicacion_id}
    ).json()
    assert [p["id"] for p in datos["results"]] == [
        notificacion.publicacion_id
    ]
    assert api.get(lista, {"publicacion": "x"}).status_code == 400
