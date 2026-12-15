"""API del panel del equipo: bandeja de alertas (Bloque 15, CU13)."""
import re

import pytest

from django.urls import reverse

from apps.catalogo.models import Carrera
from apps.monitoreo import services
from apps.monitoreo.models import AlertaCambio, CorridaMonitoreo, MonitorFuente

pytestmark = pytest.mark.django_db

URL = reverse("api:administracion:monitoreo")
URL_WEB = reverse("web:panel_monitoreo")
Estado = AlertaCambio.Estado
Prioridad = AlertaCambio.Prioridad


def url_alerta(pk):
    return reverse("api:administracion:cerrar-alerta", args=[pk])


@pytest.fixture
def equipo(api, administradora):
    """La API con sesión del equipo."""
    api.force_authenticate(administradora)
    return api


@pytest.fixture
def monitor(instituto):
    return MonitorFuente.objects.create(
        instituto=instituto, url="https://instituto.example/inscripcion"
    )


@pytest.fixture
def alerta(monitor):
    return AlertaCambio.objects.create(
        monitor=monitor, prioridad=Prioridad.ALTA,
        resumen_diff=(
            "1 línea(s) agregada(s), 1 quitada(s).\n"
            "+ Inscripción hasta el 15/12\n"
            "− Inscripción hasta el 1/12"
        ),
    )


# ---------------------------------------------------------------------
# Acceso
# ---------------------------------------------------------------------
@pytest.mark.parametrize("con_sesion, codigo", [(False, 401), (True, 403)])
def test_solo_equipo(api, estudiante, alerta, con_sesion, codigo):
    if con_sesion:
        api.force_authenticate(estudiante)
    assert api.get(URL).status_code == codigo
    respuesta = api.post(url_alerta(alerta.pk), {"accion": "revisar"})
    assert respuesta.status_code == codigo
    alerta.refresh_from_db()
    assert alerta.estado == Estado.PENDIENTE


# ---------------------------------------------------------------------
# Lectura
# ---------------------------------------------------------------------
def test_vacia(equipo):
    assert equipo.get(URL).json() == {
        "resumen": {"abiertas": 0, "altas": 0},
        "fuentes": {"total": 0, "activas": 0, "con_error": 0, "pausadas": 0},
        "corrida": None,
        "moderacion_por_revisar": 0,
        "filtro": "abiertas",
        "filtros": [
            {"valor": "abiertas", "etiqueta": "Por revisar"},
            {"valor": "revisadas", "etiqueta": "Revisadas"},
            {"valor": "descartadas", "etiqueta": "Descartadas"},
            {"valor": "todas", "etiqueta": "Todas"},
        ],
        "pagina": 1,
        "paginas": 1,
        "alertas": [],
    }


def test_datos_de_una_alerta(equipo, alerta, instituto):
    dato, = equipo.get(URL).json()["alertas"]
    assert dato.pop("detectada_en")
    assert dato == {
        "id": alerta.pk,
        "instituto_id": instituto.pk,
        "instituto": instituto.nombre,
        "url": "https://instituto.example/inscripcion",
        "prioridad": "alta",
        "prioridad_nombre": "Alta",
        "estado": "pendiente",
        "estado_nombre": "Pendiente",
        "abierta": True,
        "lineas": [
            {"tipo": "nota", "texto": "1 línea(s) agregada(s), 1 quitada(s)."},
            {"tipo": "agregada", "texto": "Inscripción hasta el 15/12"},
            {"tipo": "quitada", "texto": "Inscripción hasta el 1/12"},
        ],
        "motivo_descarte": "",
        "cerrada_por": None,
    }


def test_tarjetas_como_la_web(equipo, cliente_admin, alerta, monitor,
                              administradora):
    MonitorFuente.objects.create(
        instituto=monitor.instituto, url="https://instituto.example/otra",
        estado=MonitorFuente.Estado.CON_ERROR,
    )
    CorridaMonitoreo.objects.create(
        origen=CorridaMonitoreo.Origen.PANEL, lanzada_por=administradora,
        fuentes_revisadas=4, cambios=1, errores=2,
    )
    datos = equipo.get(URL).json()
    web = cliente_admin.get(URL_WEB).context

    assert datos["resumen"] == web["alertas"] == {"abiertas": 1, "altas": 1}
    assert datos["fuentes"] == web["resumen_fuentes"]
    assert datos["fuentes"]["con_error"] == 1
    assert datos["moderacion_por_revisar"] == (
        web["resumen_moderacion"]["por_revisar"]
    )
    corrida = datos["corrida"]
    assert corrida.pop("iniciada_en")
    assert corrida == {
        "origen": "panel",
        "lanzada_por": administradora.nombre or administradora.email,
        "fuentes_revisadas": 4, "cambios": 1, "errores": 2,
    }


@pytest.mark.parametrize(
    "filtro", ["", "abiertas", "revisadas", "descartadas", "todas", "nada"]
)
def test_filtros_y_orden_como_la_web(equipo, cliente_admin, monitor, filtro):
    for estado in Estado.values:
        for prioridad in ("baja", "alta", "media"):
            AlertaCambio.objects.create(
                monitor=monitor, estado=estado, prioridad=prioridad
            )
    datos = equipo.get(URL, {"filtro": filtro}).json()
    web = cliente_admin.get(URL_WEB, {"filtro": filtro})

    assert datos["filtro"] == web.context["filtro"]
    assert [(f["valor"], f["etiqueta"]) for f in datos["filtros"]] == (
        web.context["filtros"]
    )
    ids = [a["id"] for a in datos["alertas"]]
    assert ids and ids == [a.pk for a in web.context["alertas_pagina"]]
    # Solo las abiertas tienen botones, igual que en la página.
    html = web.content.decode()
    con_botones = re.findall(
        r'value="revisar">\s*<input type="hidden" name="pk" value="(\d+)"',
        html,
    )
    assert [a["id"] for a in datos["alertas"] if a["abierta"]] == [
        int(pk) for pk in con_botones
    ]


def test_paginas(equipo, monitor):
    for _ in range(16):
        AlertaCambio.objects.create(monitor=monitor)
    datos = equipo.get(URL).json()
    assert (datos["paginas"], len(datos["alertas"])) == (2, 15)
    datos = equipo.get(URL, {"page": 99}).json()
    assert (datos["pagina"], len(datos["alertas"])) == (2, 1)


def test_motivo_solo_en_las_descartadas(equipo, monitor, administradora):
    for estado in (Estado.REVISADA, Estado.DESCARTADA):
        AlertaCambio.objects.create(
            monitor=monitor, estado=estado, motivo_descarte="Una noticia",
            revisada_por=administradora,
        )
    datos = equipo.get(URL, {"filtro": "todas"}).json()["alertas"]
    assert {a["estado"]: a["motivo_descarte"] for a in datos} == {
        "revisada": "", "descartada": "Una noticia",
    }
    nombre = administradora.nombre or administradora.email
    assert {a["cerrada_por"] for a in datos} == {nombre}


def test_moderacion_suma_las_alertas(equipo, alerta):
    datos = equipo.get(reverse("api:administracion:moderacion")).json()
    assert datos["alertas"] == {"abiertas": 1, "altas": 1}


# ---------------------------------------------------------------------
# Revisar y descartar
# ---------------------------------------------------------------------
def test_revisar(equipo, alerta, administradora, carrera):
    antes = Carrera.objects.filter(pk=carrera.pk).values().get()
    respuesta = equipo.post(url_alerta(alerta.pk), {"accion": "revisar"})

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "nivel": "exito", "texto": "Alerta marcada como revisada.",
    }
    alerta.refresh_from_db()
    assert alerta.estado == Estado.REVISADA
    assert alerta.revisada_por == administradora
    # Cerrar una alerta nunca toca el catálogo.
    assert Carrera.objects.filter(pk=carrera.pk).values().get() == antes


@pytest.mark.parametrize("motivo", [None, "", "   "])
def test_descartar_exige_motivo(equipo, alerta, motivo):
    cuerpo = {"accion": "descartar", "motivo": motivo}
    respuesta = equipo.post(url_alerta(alerta.pk), cuerpo, format="json")
    assert respuesta.status_code == 400
    assert respuesta.json() == {
        "detail": "Indicá el motivo para descartar la alerta."
    }
    alerta.refresh_from_db()
    assert alerta.estado == Estado.PENDIENTE


def test_descartar_un_error_de_fuente(equipo, alerta, administradora):
    AlertaCambio.objects.update(estado=Estado.ERROR_FUENTE)
    respuesta = equipo.post(
        url_alerta(alerta.pk),
        {"accion": "descartar", "motivo": " Sitio en mantenimiento "},
    )
    assert respuesta.json() == {
        "nivel": "exito", "texto": "Alerta descartada.",
    }
    alerta.refresh_from_db()
    assert alerta.estado == Estado.DESCARTADA
    assert alerta.motivo_descarte == "Sitio en mantenimiento"
    assert alerta.revisada_por == administradora


@pytest.mark.parametrize("accion", ["revisar", "descartar"])
def test_alerta_ya_cerrada(equipo, alerta, accion):
    AlertaCambio.objects.update(estado=Estado.REVISADA)
    respuesta = equipo.post(
        url_alerta(alerta.pk), {"accion": accion, "motivo": "Otro"}
    )
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "nivel": "aviso", "texto": services.ALERTA_CERRADA,
    }
    alerta.refresh_from_db()
    assert (alerta.estado, alerta.motivo_descarte) == (Estado.REVISADA, "")


def test_alerta_inexistente(equipo):
    respuesta = equipo.post(url_alerta(999), {"accion": "revisar"})
    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": services.ALERTA_INEXISTENTE}


@pytest.mark.parametrize("cuerpo", [{}, {"accion": "borrar"}, ["revisar"]])
def test_accion_no_valida(equipo, alerta, cuerpo):
    respuesta = equipo.post(url_alerta(alerta.pk), cuerpo, format="json")
    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": services.ACCION_NO_VALIDA}
    alerta.refresh_from_db()
    assert alerta.estado == Estado.PENDIENTE


@pytest.mark.parametrize("cuerpo, falta", [
    ({"accion": "revisar"}, False),
    ({"accion": "revisar"}, True),
    ({"accion": "descartar", "motivo": "Una noticia"}, False),
    ({"accion": "descartar", "motivo": " "}, False),
    ({"accion": "borrar"}, False),
])
def test_mismos_mensajes_que_la_web(equipo, cliente_admin, monitor, cuerpo,
                                    falta):
    una, otra = (
        AlertaCambio.objects.create(monitor=monitor).pk for _ in range(2)
    )
    if falta:
        AlertaCambio.objects.all().delete()
    api = equipo.post(url_alerta(una), cuerpo).json()
    web = cliente_admin.post(URL_WEB, {**cuerpo, "pk": otra})
    mensaje, = [str(m) for m in web.wsgi_request._messages]
    assert (api.get("texto") or api["detail"]) == mensaje
