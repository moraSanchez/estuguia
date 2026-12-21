"""Notificaciones de la comunidad: respuestas a publicaciones propias."""
import pytest

from apps.comunidad import selectors, services
from apps.comunidad.models import (
    NotificacionComunidad,
    Publicacion,
    Respuesta,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def autora(django_user_model):
    return django_user_model.objects.create_user(
        email="autora@example.com", password="clave-segura-123",
        nombre="Lucía Pérez", declara_mayor_18=True,
    )


@pytest.fixture
def otra(django_user_model):
    return django_user_model.objects.create_user(
        email="otra@example.com", password="clave-segura-123",
        nombre="Martín Gómez", declara_mayor_18=True,
    )


@pytest.fixture
def publicacion(autora):
    return Publicacion.objects.create(
        autor=autora, tipo="consulta", categoria="cursada",
        relacion="aspirante", titulo="¿Turno noche?", texto="Texto.",
        estado=Publicacion.Estado.PUBLICADA,
    )


def responder(publicacion, autor, texto="Sí, hay turno noche."):
    return services.responder(
        publicacion, autor, texto=texto, relacion="estudiante"
    )


class CrearNotificacionTests:
    def test_responder_avisa_al_autor(self, publicacion, autora, otra):
        respuesta = responder(publicacion, otra)
        notificacion = NotificacionComunidad.objects.get()
        assert notificacion.destinatario == autora
        assert notificacion.actor == otra
        assert notificacion.publicacion == publicacion
        assert notificacion.respuesta == respuesta
        assert notificacion.leida is False
        assert selectors.notificaciones_sin_leer(autora) == 1
        assert selectors.notificaciones_sin_leer(otra) == 0

    def test_responder_lo_propio_no_avisa(self, publicacion, autora):
        responder(publicacion, autora)
        assert not NotificacionComunidad.objects.exists()

    def test_si_falla_la_respuesta_no_hay_aviso(self, publicacion, otra):
        with pytest.raises(Exception):
            responder(publicacion, otra, texto="  ")
        assert not NotificacionComunidad.objects.exists()

    def test_editar_la_respuesta_no_avisa_de_nuevo(self, publicacion, otra):
        respuesta = responder(publicacion, otra)
        services.editar_respuesta(respuesta, otra, texto="Corrijo: sí.")
        assert NotificacionComunidad.objects.count() == 1

    def test_borrar_la_respuesta_borra_el_aviso(self, publicacion, otra):
        respuesta = responder(publicacion, otra)
        services.eliminar_respuesta_propia(respuesta, otra)
        assert not NotificacionComunidad.objects.exists()


class VisiblesTests:
    def test_respuesta_en_moderacion_no_cuenta(self, publicacion, autora,
                                               otra):
        respuesta = responder(publicacion, otra)
        Respuesta.objects.filter(pk=respuesta.pk).update(
            estado=Respuesta.Estado.PENDIENTE
        )
        assert selectors.notificaciones_sin_leer(autora) == 0
        assert not selectors.notificaciones(autora).exists()
        Respuesta.objects.filter(pk=respuesta.pk).update(
            estado=Respuesta.Estado.PUBLICADA
        )
        assert selectors.notificaciones_sin_leer(autora) == 1

    def test_publicacion_oculta_no_cuenta(self, publicacion, autora, otra):
        responder(publicacion, otra)
        Publicacion.objects.filter(pk=publicacion.pk).update(
            estado=Publicacion.Estado.OCULTA
        )
        assert selectors.notificaciones_sin_leer(autora) == 0

    def test_sin_sesion_no_hay(self, publicacion, otra):
        from django.contrib.auth.models import AnonymousUser

        responder(publicacion, otra)
        assert selectors.notificaciones_sin_leer(AnonymousUser()) == 0
        assert not selectors.notificaciones(None).exists()


class MarcarLeidaTests:
    def test_marca_todas_las_de_esa_publicacion(self, publicacion, autora,
                                                otra, estudiante):
        responder(publicacion, otra)
        responder(publicacion, estudiante)
        otra_publicacion = Publicacion.objects.create(
            autor=autora, tipo="consulta", categoria="cursada",
            relacion="aspirante", titulo="Otra", texto="Texto.",
            estado=Publicacion.Estado.PUBLICADA,
        )
        responder(otra_publicacion, otra)
        primera = selectors.notificaciones(autora).filter(
            publicacion=publicacion
        ).first()
        marcada = services.marcar_notificacion_leida(autora, primera.pk)
        assert marcada.publicacion_id == publicacion.pk
        assert selectors.notificaciones_sin_leer(autora) == 1

    def test_nadie_marca_una_ajena(self, publicacion, autora, otra):
        responder(publicacion, otra)
        notificacion = NotificacionComunidad.objects.get()
        marcada = services.marcar_notificacion_leida(otra, notificacion.pk)
        assert marcada is None
        notificacion.refresh_from_db()
        assert notificacion.leida is False

    def test_marcar_todas(self, publicacion, autora, otra, estudiante):
        responder(publicacion, otra)
        responder(publicacion, estudiante)
        assert services.marcar_notificaciones_leidas(autora) == 2
        assert selectors.notificaciones_sin_leer(autora) == 0
        assert services.marcar_notificaciones_leidas(autora) == 0

    def test_marcar_todas_no_toca_las_ajenas(self, publicacion, autora,
                                             otra):
        responder(publicacion, otra)
        assert services.marcar_notificaciones_leidas(otra) == 0
        assert selectors.notificaciones_sin_leer(autora) == 1


def test_filtrar_una_publicacion(publicacion, autora):
    Publicacion.objects.create(
        autor=autora, tipo="consulta", categoria="cursada",
        relacion="aspirante", titulo="Otra", texto="Texto.",
        estado=Publicacion.Estado.PUBLICADA,
    )
    assert list(
        selectors.publicaciones(autora, publicacion=publicacion.pk)
    ) == [publicacion]
