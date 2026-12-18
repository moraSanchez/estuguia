"""API del panel del equipo: moderación de la comunidad (Bloque 11)."""
import re

import pytest

from django.urls import reverse

from apps.comunidad.models import (
    Denuncia,
    DenunciaRespuesta,
    Publicacion,
    Respuesta,
)

pytestmark = pytest.mark.django_db

URL = reverse("api:administracion:moderacion")
URL_WEB = reverse("web:panel_moderacion")
FILTROS = ["pendientes", "denunciadas", "ocultas", "publicadas",
           "rechazadas"]


def url_publicacion(pk):
    return reverse("api:administracion:moderar-publicacion", args=[pk])


def url_respuesta(pk):
    return reverse("api:administracion:moderar-respuesta", args=[pk])


def crear(autor, **datos):
    return Publicacion.objects.create(**{
        "autor": autor, "tipo": "consulta", "categoria": "cursada",
        "titulo": "¿Turno noche?", "texto": "Quiero saber si hay noche.",
        "relacion": "aspirante", **datos,
    })


def responder(publicacion, autor, **datos):
    return Respuesta.objects.create(**{
        "publicacion": publicacion, "autor": autor,
        "texto": "Sí, hay turno.", "relacion": "estudiante", **datos,
    })


@pytest.fixture
def equipo(api, administradora):
    """La API con sesión del equipo."""
    api.force_authenticate(administradora)
    return api


# ---------------------------------------------------------------------
# Acceso
# ---------------------------------------------------------------------
@pytest.mark.parametrize("con_sesion, codigo", [(False, 401), (True, 403)])
def test_solo_equipo(api, estudiante, con_sesion, codigo):
    publicacion = crear(estudiante)
    respuesta = responder(publicacion, estudiante)
    if con_sesion:
        api.force_authenticate(estudiante)
    assert api.get(URL).status_code == codigo
    for url in (url_publicacion(publicacion.pk), url_respuesta(respuesta.pk)):
        assert api.post(url, {"accion": "eliminar"}).status_code == codigo
    assert Publicacion.objects.exists() and Respuesta.objects.exists()


# ---------------------------------------------------------------------
# Lectura
# ---------------------------------------------------------------------
def test_vacia(equipo):
    datos = equipo.get(URL).json()
    assert datos["filtro"] == "pendientes"
    assert (datos["pagina"], datos["paginas"]) == (1, 1)
    assert datos["publicaciones"] == datos["respuestas"] == []
    assert datos["filtros"] == [
        {"valor": "pendientes", "etiqueta": "En moderación", "cantidad": 0},
        {"valor": "denunciadas", "etiqueta": "Con denuncias", "cantidad": 0},
        {"valor": "ocultas", "etiqueta": "Ocultas", "cantidad": 0},
        {"valor": "publicadas", "etiqueta": "Publicadas", "cantidad": None},
        {"valor": "rechazadas", "etiqueta": "Rechazadas", "cantidad": None},
    ]


def test_datos_de_una_publicacion(equipo, administradora, estudiante,
                                  instituto):
    resena = crear(
        estudiante, tipo="resena", categoria="", instituto=instituto,
        puntaje=4, estado="publicada", moderada_por=administradora,
    )
    Denuncia.objects.create(publicacion=resena, usuario=estudiante,
                            motivo="spam")
    Denuncia.objects.create(publicacion=resena, usuario=administradora,
                            motivo="vieja", revisada=True)
    dato, = equipo.get(URL, {"filtro": "denunciadas"}).json()["publicaciones"]
    assert dato["autor"] == "Luna"
    assert dato["autor_email"] == estudiante.email
    assert dato["tipo_nombre"] == "Reseña"
    assert dato["categoria_nombre"] == ""
    assert dato["estado_nombre"] == "Publicada"
    assert (dato["instituto"], dato["puntaje"]) == (instituto.nombre, 4)
    assert dato["moderada_por"] == "Agustina"
    assert [d["motivo"] for d in dato["denuncias"]] == ["spam"]


def test_consulta_sin_instituto_ni_moderadora(equipo, estudiante):
    crear(estudiante)
    dato, = equipo.get(URL).json()["publicaciones"]
    assert dato["categoria_nombre"] == "Cursada"
    assert dato["instituto"] is dato["puntaje"] is dato["moderada_por"] is None


def test_solo_respuestas_denunciadas(equipo, administradora, estudiante):
    publicacion = crear(estudiante, estado="publicada")
    denunciada = responder(publicacion, estudiante)
    DenunciaRespuesta.objects.create(respuesta=denunciada,
                                     usuario=administradora, motivo="spam")
    responder(publicacion, estudiante)
    responder(publicacion, estudiante, estado="pendiente")
    revisada = responder(publicacion, estudiante)
    DenunciaRespuesta.objects.create(respuesta=revisada,
                                     usuario=administradora, revisada=True)
    datos = equipo.get(URL).json()
    dato, = datos["respuestas"]
    assert datos["resumen"]["respuestas"] == 1
    assert dato["id"] == denunciada.pk
    # Publicada: la app muestra «Desestimar denuncias».
    assert (dato["estado"], dato["estado_nombre"]) == (
        "publicada", "Publicada"
    )
    assert [d["motivo"] for d in dato["denuncias"]] == ["spam"]
    assert dato["denuncias"][0]["creada_en"]


def test_respuesta_oculta_por_el_umbral(equipo, administradora,
                                        estudiante):
    """En moderación por denuncias: la app muestra «Publicar»."""
    publicacion = crear(estudiante, estado="publicada")
    oculta = responder(publicacion, estudiante, estado="pendiente")
    DenunciaRespuesta.objects.create(respuesta=oculta,
                                     usuario=administradora, motivo="x")
    DenunciaRespuesta.objects.create(respuesta=oculta, usuario=estudiante,
                                     motivo="vieja", revisada=True)
    dato, = equipo.get(URL).json()["respuestas"]
    assert dato["estado"] == "pendiente"
    assert dato["estado_nombre"] == "En moderación"
    assert [d["motivo"] for d in dato["denuncias"]] == ["x"]
    assert dato["publicacion_titulo"] == "¿Turno noche?"
    assert dato["relacion_nombre"] == "Estudiante"


def test_mismo_contenido_y_botones_que_la_web(
    equipo, cliente_admin, estudiante
):
    """Cada filtro: mismas publicaciones, orden, contadores y botones."""
    for estado in Publicacion.Estado.values:
        crear(estudiante, estado=estado)
        denunciada = crear(estudiante, estado=estado)
        Denuncia.objects.create(publicacion=denunciada, usuario=estudiante)
    for filtro in FILTROS:
        datos = equipo.get(URL, {"filtro": filtro}).json()
        web = cliente_admin.get(URL_WEB, {"filtro": filtro})
        assert datos["resumen"] == web.context["resumen_moderacion"]
        assert [p["id"] for p in datos["publicaciones"]] == [
            p.pk for p in web.context["pagina"]
        ]
        html = web.content.decode()
        botones = re.findall(
            r'name="pk" value="(\d+)">\s*'
            r'<input type="hidden" name="accion" value="(\w+)"', html
        )
        assert botones == [
            (str(p["id"]), accion)
            for p in datos["publicaciones"] for accion in p["acciones"]
        ]
        assert botones


def test_filtro_y_pagina_invalidos_como_la_web(equipo, estudiante):
    for _ in range(16):
        crear(estudiante)
    assert equipo.get(URL, {"filtro": "xx"}).json()["filtro"] == "pendientes"
    primera = equipo.get(URL, {"page": "xx"}).json()
    assert (primera["pagina"], primera["paginas"]) == (1, 2)
    assert len(primera["publicaciones"]) == 15
    ultima = equipo.get(URL, {"page": 99}).json()
    assert ultima["pagina"] == 2
    assert len(ultima["publicaciones"]) == 1


def test_consultas_constantes(equipo, estudiante, django_assert_num_queries):
    """Más publicaciones no suman consultas a la base."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    def denunciada():
        DenunciaRespuesta.objects.create(
            respuesta=responder(crear(estudiante), estudiante),
            usuario=estudiante,
        )

    denunciada()
    with CaptureQueriesContext(connection) as antes:
        equipo.get(URL)
    for _ in range(5):
        denunciada()
    with django_assert_num_queries(len(antes)):
        equipo.get(URL)


# ---------------------------------------------------------------------
# Acciones
# ---------------------------------------------------------------------
@pytest.mark.parametrize("accion, estado, mensaje", [
    ("publicar", "publicada", "«¿Turno noche?» publicada."),
    ("rechazar", "rechazada", "«¿Turno noche?» rechazada."),
    ("ocultar", "oculta", "«¿Turno noche?» quedó oculta."),
])
def test_moderar_publicacion(equipo, administradora, estudiante, accion,
                             estado, mensaje):
    publicacion = crear(estudiante)
    Denuncia.objects.create(publicacion=publicacion, usuario=estudiante)
    respuesta = equipo.post(url_publicacion(publicacion.pk),
                            {"accion": accion}, format="json")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"mensaje": mensaje}
    publicacion.refresh_from_db()
    assert publicacion.estado == estado
    assert publicacion.moderada_por == administradora
    assert publicacion.moderada_en is not None
    assert Denuncia.objects.get().revisada


def test_desestimar_no_cambia_la_publicacion(equipo, estudiante):
    publicacion = crear(estudiante, estado="publicada")
    Denuncia.objects.create(publicacion=publicacion, usuario=estudiante)
    respuesta = equipo.post(url_publicacion(publicacion.pk),
                            {"accion": "desestimar"}, format="json")
    assert respuesta.json()["mensaje"] == (
        "Denuncias de «¿Turno noche?» desestimadas."
    )
    publicacion.refresh_from_db()
    assert publicacion.estado == "publicada"
    assert Denuncia.objects.get().revisada


def test_eliminar_publicacion_borra_solo_lo_suyo(equipo, estudiante):
    publicacion, otra = crear(estudiante), crear(estudiante)
    for objeto in (publicacion, otra):
        responder(objeto, estudiante)
        Denuncia.objects.create(publicacion=objeto, usuario=estudiante)
    respuesta = equipo.post(url_publicacion(publicacion.pk),
                            {"accion": "eliminar"}, format="json")
    assert respuesta.json()["mensaje"] == (
        "«¿Turno noche?» eliminada junto con sus respuestas y denuncias."
    )
    assert Publicacion.objects.get() == otra
    assert Respuesta.objects.get().publicacion == otra
    assert Denuncia.objects.get().publicacion == otra


@pytest.mark.parametrize("accion, estado, mensaje", [
    ("publicar", "publicada", "Respuesta publicada."),
    ("rechazar", "rechazada", "Respuesta rechazada."),
    ("eliminar", None, "Respuesta eliminada."),
])
def test_moderar_respuesta(equipo, estudiante, accion, estado, mensaje):
    publicacion = crear(estudiante, estado="publicada")
    pk = responder(publicacion, estudiante, estado="pendiente").pk
    respuesta = equipo.post(url_respuesta(pk), {"accion": accion},
                            format="json")
    assert respuesta.json() == {"mensaje": mensaje}
    actual = Respuesta.objects.filter(pk=pk).first()
    assert (actual.estado if actual else None) == estado
    assert Publicacion.objects.filter(pk=publicacion.pk).exists()


@pytest.mark.parametrize("cuerpo", [
    {}, {"accion": "borrar"}, {"accion": None}, {"accion": ["publicar"]}, [],
])
def test_accion_invalida(equipo, estudiante, cuerpo):
    publicacion = crear(estudiante)
    respuesta = equipo.post(url_publicacion(publicacion.pk), cuerpo,
                            format="json")
    assert respuesta.status_code == 400
    assert respuesta.json()["detail"] == "Acción de moderación no válida."
    publicacion.refresh_from_db()
    assert publicacion.estado == "pendiente"


@pytest.mark.parametrize("accion", ["ocultar", "desestimar"])
def test_acciones_que_no_son_de_respuestas(equipo, estudiante, accion):
    respuesta = responder(crear(estudiante), estudiante)
    assert equipo.post(url_respuesta(respuesta.pk), {"accion": accion},
                       format="json").status_code == 400


@pytest.mark.parametrize("url", [url_publicacion, url_respuesta])
def test_elemento_que_ya_no_existe(equipo, url):
    respuesta = equipo.post(url(999), {"accion": "publicar"}, format="json")
    assert respuesta.status_code == 404
    assert respuesta.json()["detail"] == "Ese elemento ya no existe."
