"""Django Admin de la comunidad: moderar y eliminar."""
import pytest

from django.urls import reverse

from apps.comunidad.models import Denuncia, Publicacion

pytestmark = pytest.mark.django_db

LISTADO = "admin:comunidad_publicacion_changelist"


@pytest.fixture
def publicacion(estudiante):
    return Publicacion.objects.create(
        autor=estudiante, tipo="consulta", categoria="cursada",
        titulo="¿Turno noche?", texto="Quiero saber si hay turno noche.",
        relacion="aspirante",
    )


def test_acciones_del_listado(cliente_admin, publicacion):
    respuesta = cliente_admin.get(reverse(LISTADO))
    acciones = list(respuesta.context["action_form"].fields["action"].choices)
    nombres = [valor for valor, _ in acciones]
    assert nombres[1:] == ["accion_aprobar", "accion_rechazar",
                           "accion_ocultar", "delete_selected"]
    assert "Comunidad" in respuesta.content.decode()


def test_eliminar_seleccionadas(cliente_admin, publicacion, estudiante):
    Denuncia.objects.create(publicacion=publicacion, usuario=estudiante)
    datos = {"action": "delete_selected",
             "_selected_action": [publicacion.pk]}
    confirmar = cliente_admin.post(reverse(LISTADO), datos)
    assert confirmar.status_code == 200  # pantalla de confirmación
    cliente_admin.post(reverse(LISTADO), {**datos, "post": "yes"})
    assert not Publicacion.objects.exists()
    assert not Denuncia.objects.exists()  # en cascada


def test_eliminar_desde_el_detalle(cliente_admin, publicacion):
    url = reverse("admin:comunidad_publicacion_delete",
                  args=[publicacion.pk])
    assert cliente_admin.get(url).status_code == 200
    cliente_admin.post(url, {"post": "yes"})
    assert not Publicacion.objects.exists()


def test_aprobar(cliente_admin, publicacion):
    cliente_admin.post(reverse(LISTADO), {
        "action": "accion_aprobar", "_selected_action": [publicacion.pk],
    })
    publicacion.refresh_from_db()
    assert publicacion.estado == Publicacion.Estado.PUBLICADA


def _url_fila(modelo, pk, accion):
    return reverse(f"admin:comunidad_{modelo}_moderar", args=[pk, accion])


def test_botones_por_fila(cliente_admin, publicacion):
    contenido = cliente_admin.get(reverse(LISTADO)).content.decode()
    assert _url_fila("publicacion", publicacion.pk, "aprobar") in contenido
    assert "eg-pill--peligro" in contenido  # Eliminar

    respuesta = cliente_admin.post(
        _url_fila("publicacion", publicacion.pk, "aprobar")
    )
    assert respuesta.status_code == 302
    publicacion.refresh_from_db()
    assert publicacion.estado == Publicacion.Estado.PUBLICADA

    cliente_admin.post(_url_fila("publicacion", publicacion.pk, "rechazar"))
    publicacion.refresh_from_db()
    assert publicacion.estado == Publicacion.Estado.RECHAZADA


def test_boton_por_fila_solo_por_post(cliente_admin, publicacion):
    url = _url_fila("publicacion", publicacion.pk, "aprobar")
    assert cliente_admin.get(url).status_code == 405
    assert cliente_admin.post(
        _url_fila("publicacion", publicacion.pk, "inventada")
    ).status_code == 403


def test_denuncia_ocultar_y_desestimar(cliente_admin, publicacion,
                                       estudiante):
    denuncia = Denuncia.objects.create(publicacion=publicacion,
                                       usuario=estudiante)
    cliente_admin.post(_url_fila("denuncia", denuncia.pk, "ocultar"))
    publicacion.refresh_from_db()
    denuncia.refresh_from_db()
    assert publicacion.estado == Publicacion.Estado.OCULTA
    assert denuncia.revisada
