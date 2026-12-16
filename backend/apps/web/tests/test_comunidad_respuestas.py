"""Comunidad en el sitio: editar, eliminar y denunciar respuestas."""
import pytest

from django.urls import reverse

from apps.comunidad import services
from apps.comunidad.models import DenunciaRespuesta, Publicacion, Respuesta

pytestmark = pytest.mark.django_db

LISTA = "/comunidad/"
PANEL = "/panel/moderacion/"
MOTIVO = services.MOTIVOS_DENUNCIA[1]
Estado = Respuesta.Estado


@pytest.fixture
def respuesta(administradora, estudiante):
    """De ``estudiante``, en una publicación ajena."""
    publicacion = Publicacion.objects.create(
        autor=administradora, tipo="consulta", categoria="cursada",
        relacion="egresado", titulo="¿Turno noche?", texto="Texto.",
        estado=Publicacion.Estado.PUBLICADA,
    )
    return Respuesta.objects.create(
        publicacion=publicacion, autor=estudiante, relacion="estudiante",
        texto="Sí, hay turno noche.", estado=Estado.PUBLICADA,
    )


def ruta(accion, respuesta):
    return reverse(f"web:comunidad_respuesta_{accion}", args=[respuesta.pk])


def html_de(client, url=LISTA):
    return client.get(url).content.decode()


def test_menu_segun_quien_mira(client, respuesta, estudiante, administradora):
    editar, denunciar = (ruta(a, respuesta) for a in ("editar", "denunciar"))
    html = html_de(client)
    assert editar not in html and denunciar not in html
    assert (f"{reverse('web:ingresar')}?next=/comunidad/%23respuesta-"
            f"{respuesta.pk}") in html
    client.force_login(estudiante)  # quien la escribió
    html = html_de(client)
    assert editar in html and ruta("eliminar", respuesta) in html
    assert denunciar not in html
    client.force_login(administradora)
    html = html_de(client)
    assert denunciar in html and editar not in html


@pytest.mark.parametrize("estado", [Estado.PUBLICADA, Estado.PENDIENTE])
def test_editar_conserva_el_estado(client, respuesta, estudiante, estado):
    Respuesta.objects.update(estado=estado)
    client.force_login(estudiante)
    pagina = client.post(ruta("editar", respuesta),
                         {"texto": "  También hay tarde. "}, follow=True)
    assert pagina.redirect_chain[0][0] == f"{LISTA}#respuesta-{respuesta.pk}"
    assert "data-mensaje" not in pagina.content.decode()
    respuesta.refresh_from_db()
    assert respuesta.texto == "También hay tarde."
    assert respuesta.estado == estado


def test_responder_se_publica_al_instante(client, respuesta, estudiante):
    publicacion = respuesta.publicacion
    client.force_login(estudiante)
    pagina = client.post(
        reverse("web:comunidad_responder", args=[publicacion.pk]),
        {"texto": "Y los sábados.", "relacion": "estudiante"}, follow=True,
    )
    nueva = Respuesta.objects.get(texto="Y los sábados.")
    assert nueva.estado == Estado.PUBLICADA
    assert pagina.redirect_chain[0][0] == f"{LISTA}#respuesta-{nueva.pk}"
    html = pagina.content.decode()
    assert "data-mensaje" not in html and "moderación" not in html
    client.logout()
    assert "Y los sábados." in html_de(client)  # la ve cualquiera


def test_el_equipo_elimina_cualquiera(client, respuesta, administradora,
                                      django_user_model):
    otra = django_user_model.objects.create_user(
        email="otra@example.com", password="clave-segura-123", nombre="O",
    )
    client.force_login(otra)
    assert ruta("eliminar", respuesta) not in html_de(client)
    assert client.post(ruta("eliminar", respuesta)).status_code == 404
    client.force_login(administradora)
    assert ruta("eliminar", respuesta) in html_de(client)
    client.post(ruta("eliminar", respuesta))
    assert not Respuesta.objects.exists()


def test_editar_no_acepta_un_texto_vacio(client, respuesta, estudiante):
    client.force_login(estudiante)
    client.post(ruta("editar", respuesta), {"texto": "      "})
    respuesta.refresh_from_db()
    assert respuesta.texto == "Sí, hay turno noche."


def test_eliminar(client, respuesta, estudiante):
    client.force_login(estudiante)
    pagina = client.post(ruta("eliminar", respuesta), follow=True)
    assert "data-mensaje" not in pagina.content.decode()
    assert not Respuesta.objects.exists() and Publicacion.objects.exists()


def test_solo_la_gestiona_quien_la_escribio(client, respuesta, estudiante,
                                            administradora):
    for accion in ("editar", "eliminar", "denunciar"):
        assert reverse("web:ingresar") in client.post(
            ruta(accion, respuesta)).url
    client.force_login(administradora)  # ni el equipo edita lo ajeno
    assert client.post(ruta("editar", respuesta),
                       {"texto": "Cambiada"}).status_code == 404
    client.force_login(estudiante)  # la propia no se denuncia
    assert client.post(ruta("denunciar", respuesta),
                       {"motivo": MOTIVO}).status_code == 404
    Respuesta.objects.update(estado=Estado.RECHAZADA)
    assert client.post(ruta("editar", respuesta),
                       {"texto": "Cambiada"}).status_code == 404
    assert Respuesta.objects.get().texto == "Sí, hay turno noche."
    assert not DenunciaRespuesta.objects.exists()


def test_denunciar_llega_al_panel_y_se_desestima(client, respuesta,
                                                 administradora):
    client.force_login(administradora)
    pagina = client.post(ruta("denunciar", respuesta),
                         {"motivo": MOTIVO, "detalle": " Grave "},
                         follow=True)
    html = pagina.content.decode()
    assert "Ya la denunciaste" in html and "data-mensaje" not in html
    assert DenunciaRespuesta.objects.get().motivo == f"{MOTIVO}: Grave"
    respuesta.refresh_from_db()
    assert respuesta.estado == Estado.PUBLICADA

    panel = client.get(PANEL)
    assert panel.context["respuestas"] == [respuesta]
    assert panel.context["resumen_moderacion"]["respuestas"] == 1
    html = panel.content.decode()
    assert f"{MOTIVO}: Grave" in html and "Desestimar denuncias" in html
    client.post(PANEL, {"objeto": "respuesta", "pk": respuesta.pk,
                        "accion": "publicar"})
    assert DenunciaRespuesta.objects.get().revisada
    assert client.get(PANEL).context["respuestas"] == []
    assert Respuesta.objects.get().estado == Estado.PUBLICADA


def test_denuncia_sin_motivo_valido(client, respuesta, administradora):
    client.force_login(administradora)
    client.post(ruta("denunciar", respuesta), {"motivo": "Porque sí"})
    assert not DenunciaRespuesta.objects.exists()


def test_tres_denuncias_la_mandan_a_moderacion(client, respuesta,
                                               django_user_model):
    for numero in range(services.UMBRAL_DENUNCIAS):
        assert respuesta.texto in html_de(client)
        persona = django_user_model.objects.create_user(
            email=f"p{numero}@example.com", password="clave-segura-123",
            nombre="P",
        )
        assert services.denunciar_respuesta(respuesta, persona, motivo="x")
        # Una por persona.
        assert not services.denunciar_respuesta(respuesta, persona)
    respuesta.refresh_from_db()
    assert respuesta.estado == Estado.PENDIENTE
    assert respuesta.texto not in html_de(client)
    # Al editarla no vuelve sola a la vista.
    services.editar_respuesta(respuesta, respuesta.autor, texto="Otra cosa")
    respuesta.refresh_from_db()
    assert respuesta.estado == Estado.PENDIENTE


@pytest.mark.parametrize("pagina", ["terminos", "privacidad"])
def test_paginas_legales_sin_cartel_de_borrador(client, pagina):
    html = html_de(client, reverse(f"web:{pagina}"))
    assert "Borrador:" not in html and "texto definitivo" not in html
