"""Pestaña Moderación del panel del equipo."""
import pytest

from django.urls import reverse

from apps.comunidad.models import (
    Denuncia,
    DenunciaRespuesta,
    Publicacion,
    Respuesta,
)

pytestmark = pytest.mark.django_db

URL = "web:panel_moderacion"


@pytest.fixture
def publicacion(estudiante):
    return Publicacion.objects.create(
        autor=estudiante, tipo="consulta", categoria="cursada",
        titulo="¿Turno noche?", texto="Quiero saber si hay turno noche.",
        relacion="aspirante",
    )


def _moderar(client, objeto, pk, accion):
    return client.post(reverse(URL), {"objeto": objeto, "pk": pk,
                                      "accion": accion})


def test_solo_equipo(client, estudiante):
    assert client.get(reverse(URL)).status_code == 302
    client.force_login(estudiante)
    assert client.get(reverse(URL)).url == reverse("web:inicio")
    assert _moderar(client, "publicacion", 1, "eliminar").url == reverse(
        "web:inicio"
    )


def test_lista_pendientes_y_publica(cliente_admin, publicacion):
    respuesta = cliente_admin.get(reverse(URL))
    assert respuesta.status_code == 200
    assert [p.pk for p in respuesta.context["pagina"]] == [publicacion.pk]
    assert respuesta.context["resumen_moderacion"]["pendientes"] == 1

    _moderar(cliente_admin, "publicacion", publicacion.pk, "publicar")
    publicacion.refresh_from_db()
    assert publicacion.estado == Publicacion.Estado.PUBLICADA
    assert not cliente_admin.get(reverse(URL)).context["pagina"].object_list


def test_rechazar_y_eliminar(cliente_admin, publicacion, estudiante):
    _moderar(cliente_admin, "publicacion", publicacion.pk, "rechazar")
    publicacion.refresh_from_db()
    assert publicacion.estado == Publicacion.Estado.RECHAZADA
    Denuncia.objects.create(publicacion=publicacion, usuario=estudiante)
    _moderar(cliente_admin, "publicacion", publicacion.pk, "eliminar")
    assert not Publicacion.objects.exists()
    assert not Denuncia.objects.exists()


def test_denuncias(cliente_admin, publicacion, estudiante):
    Denuncia.objects.create(publicacion=publicacion, usuario=estudiante,
                            motivo="spam")
    lista = cliente_admin.get(reverse(URL), {"filtro": "denunciadas"})
    assert "spam" in lista.content.decode()
    _moderar(cliente_admin, "publicacion", publicacion.pk, "desestimar")
    assert Denuncia.objects.get().revisada


def test_respuestas(cliente_admin, publicacion, estudiante):
    publicacion.estado = Publicacion.Estado.PUBLICADA
    publicacion.save()
    respuesta = Respuesta.objects.create(
        publicacion=publicacion, autor=estudiante, texto="Sí, hay turno.",
        relacion="estudiante", estado=Respuesta.Estado.PENDIENTE,
    )
    # En moderación pero sin denuncias: no llega al panel.
    assert cliente_admin.get(reverse(URL)).context["respuestas"] == []
    DenunciaRespuesta.objects.create(respuesta=respuesta, usuario=estudiante)
    assert cliente_admin.get(reverse(URL)).context["respuestas"] == [
        respuesta
    ]
    _moderar(cliente_admin, "respuesta", respuesta.pk, "publicar")
    respuesta.refresh_from_db()
    assert respuesta.estado == Respuesta.Estado.PUBLICADA
    _moderar(cliente_admin, "respuesta", respuesta.pk, "eliminar")
    assert not Respuesta.objects.exists()


def test_accion_invalida(cliente_admin, publicacion):
    _moderar(cliente_admin, "respuesta", publicacion.pk, "ocultar")
    publicacion.refresh_from_db()
    assert publicacion.estado == Publicacion.Estado.PENDIENTE
