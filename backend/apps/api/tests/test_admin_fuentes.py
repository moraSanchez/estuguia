"""API del panel del equipo: fuentes vigiladas (Bloque 16, RF16)."""
import re

import pytest

from django.urls import reverse

from apps.catalogo.ingesta.scraping.cliente import ClienteEtico
from apps.catalogo.models import Carrera, Instituto
from apps.catalogo.tests.red_falsa import ERROR_SSL, SesionFalsa, html, robots
from apps.monitoreo import services
from apps.monitoreo.models import AlertaCambio, CorridaMonitoreo, MonitorFuente

pytestmark = pytest.mark.django_db

URL = reverse("api:administracion:fuentes")
URL_IMPORTAR = reverse("api:administracion:importar-sitios")
URL_WEB = reverse("web:panel_monitoreo")
SITIO = "https://instituto.example"
PAGINA = f"{SITIO}/inscripcion"
Estado = MonitorFuente.Estado


def url_chequear(pk):
    return reverse("api:administracion:chequear-fuente", args=[pk])


@pytest.fixture
def equipo(api, administradora):
    """La API con sesión del equipo."""
    api.force_authenticate(administradora)
    return api


@pytest.fixture
def monitor(instituto):
    return MonitorFuente.objects.create(instituto=instituto, url=PAGINA)


@pytest.fixture(autouse=True)
def red(monkeypatch):
    """Ninguna prueba sale a internet: el cliente usa una red falsa."""
    rutas = {**robots(SITIO), **html(PAGINA, "<p>Inscripción abierta</p>")}

    def cliente():
        return ClienteEtico(
            user_agent="ESTUGUIA-bot/1.0", demora=0,
            sesion=SesionFalsa(rutas), dormir=lambda s: None,
            reloj=lambda: 0.0,
        )

    monkeypatch.setattr("apps.monitoreo.services.cliente_panel", cliente)
    return rutas


# ---------------------------------------------------------------------
# Acceso
# ---------------------------------------------------------------------
@pytest.mark.parametrize("con_sesion, codigo", [(False, 401), (True, 403)])
def test_solo_equipo(api, estudiante, monitor, con_sesion, codigo):
    Instituto.objects.update(sitio_web=SITIO)
    if con_sesion:
        api.force_authenticate(estudiante)
    assert api.get(URL).status_code == codigo
    assert api.post(URL_IMPORTAR).status_code == codigo
    assert api.post(url_chequear(monitor.pk)).status_code == codigo
    monitor.refresh_from_db()
    assert monitor.ultimo_chequeo is None
    assert MonitorFuente.objects.count() == 1


# ---------------------------------------------------------------------
# Lista
# ---------------------------------------------------------------------
def test_vacia(equipo):
    assert equipo.get(URL).json() == {
        "estado": "",
        "estados": [
            {"valor": "", "etiqueta": "Todas"},
            {"valor": "activo", "etiqueta": "Activos"},
            {"valor": "pausado", "etiqueta": "Pausados"},
            {"valor": "con_error", "etiqueta": "Con error"},
            {"valor": "excluido", "etiqueta": "Excluidos"},
        ],
        "pagina": 1,
        "paginas": 1,
        "fuentes": [],
    }


def test_datos_de_una_fuente(equipo, monitor, instituto):
    AlertaCambio.objects.create(monitor=monitor)
    AlertaCambio.objects.create(
        monitor=monitor, estado=AlertaCambio.Estado.REVISADA
    )
    assert equipo.get(URL).json()["fuentes"] == [{
        "id": monitor.pk,
        "instituto": instituto.nombre,
        "url": PAGINA,
        "estado": "activo",
        "estado_nombre": "Activo",
        "alertas_abiertas": 1,
        "ultimo_chequeo": None,
        "ultimo_cambio": None,
        "fallos_consecutivos": 0,
        "ultimo_error": "",
        "se_puede_chequear": True,
    }]


@pytest.mark.parametrize(
    "estado", ["", "activo", "pausado", "con_error", "excluido", "nada"]
)
def test_filtros_y_orden_como_la_web(equipo, cliente_admin, instituto,
                                     estado):
    for numero, valor in enumerate(Estado.values):
        MonitorFuente.objects.create(
            instituto=instituto, url=f"{SITIO}/{numero}", estado=valor
        )
    datos = equipo.get(URL, {"estado": estado}).json()
    web = cliente_admin.get(URL_WEB, {"fuentes": estado})

    assert datos["estado"] == web.context["estado_fuentes"]
    assert [(e["valor"], e["etiqueta"]) for e in datos["estados"][1:]] == (
        web.context["estados_fuente"]
    )
    ids = [f["id"] for f in datos["fuentes"]]
    assert ids and ids == [f.pk for f in web.context["fuentes"]]
    # «Chequear ahora» aparece en las mismas fuentes que en la página.
    con_boton = re.findall(
        r'value="chequear">\s*<input type="hidden" name="pk" value="(\d+)"',
        web.content.decode(),
    )
    assert [f["id"] for f in datos["fuentes"] if f["se_puede_chequear"]] == [
        int(pk) for pk in con_boton
    ]


def test_paginas(equipo, instituto):
    for numero in range(26):
        MonitorFuente.objects.create(
            instituto=instituto, url=f"{SITIO}/{numero}"
        )
    datos = equipo.get(URL).json()
    assert (datos["paginas"], len(datos["fuentes"])) == (2, 25)
    datos = equipo.get(URL, {"page": 99}).json()
    assert (datos["pagina"], len(datos["fuentes"])) == (2, 1)


# ---------------------------------------------------------------------
# Chequear ahora
# ---------------------------------------------------------------------
def test_chequear(equipo, monitor, red, administradora, carrera):
    antes = Carrera.objects.filter(pk=carrera.pk).values().get()
    nombre = monitor.instituto.nombre

    respuesta = equipo.post(url_chequear(monitor.pk))
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "nivel": "exito",
        "texto": f"Primera versión de {nombre} guardada como base.",
    }
    corrida = CorridaMonitoreo.objects.get()
    assert corrida.origen == CorridaMonitoreo.Origen.PANEL
    assert corrida.lanzada_por == administradora

    # La respuesta falsa se lee una sola vez: se repone en cada chequeo.
    red.update(html(PAGINA, "<p>Inscripción abierta</p>"))
    assert equipo.post(url_chequear(monitor.pk)).json() == {
        "nivel": "exito", "texto": f"{nombre}: sin cambios.",
    }

    red.update(html(PAGINA, "<p>Inscripción cerrada</p>"))
    assert equipo.post(url_chequear(monitor.pk)).json() == {
        "nivel": "exito",
        "texto": f"Se detectó un cambio en {nombre}: quedó una alerta de "
                 "prioridad alta para revisar.",
    }
    assert AlertaCambio.objects.get().estado == AlertaCambio.Estado.PENDIENTE
    # El monitoreo solo crea alertas: nunca toca el catálogo.
    assert Carrera.objects.filter(pk=carrera.pk).values().get() == antes


def test_chequear_un_sitio_caido(equipo, monitor, red, settings):
    settings.MONITOREO_UMBRAL_FALLOS = 1
    red[PAGINA] = ERROR_SSL
    datos = equipo.post(url_chequear(monitor.pk)).json()
    assert datos["nivel"] == "aviso"
    assert datos["texto"].startswith("No se pudo acceder a ")
    assert datos["texto"].endswith("Se creó una alerta de error de fuente.")
    fuente, = equipo.get(URL, {"estado": "con_error"}).json()["fuentes"]
    assert fuente["fallos_consecutivos"] == 1
    assert fuente["ultimo_error"] and fuente["ultimo_chequeo"]


def test_chequear_excluida_o_inexistente(equipo, monitor):
    MonitorFuente.objects.update(estado=Estado.EXCLUIDO)
    for pk in (monitor.pk, 999):
        respuesta = equipo.post(url_chequear(pk))
        assert respuesta.status_code == 404
        assert respuesta.json() == {"detail": services.FUENTE_INEXISTENTE}
    assert not CorridaMonitoreo.objects.exists()


# ---------------------------------------------------------------------
# Importar sitios
# ---------------------------------------------------------------------
def test_importar(equipo, instituto):
    instituto.sitio_web = SITIO
    instituto.save()

    datos = equipo.post(URL_IMPORTAR).json()
    assert datos["nivel"] == "exito"
    assert datos["texto"].startswith("Se agregaron 1 sitio(s)")
    fuente = MonitorFuente.objects.get()
    assert (fuente.url, fuente.ultimo_chequeo) == (SITIO, None)

    datos = equipo.post(URL_IMPORTAR).json()
    assert datos["texto"].startswith("No había sitios nuevos")
    assert MonitorFuente.objects.count() == 1


def test_importar_respeta_a_los_excluidos(equipo, monitor, instituto):
    instituto.sitio_web = SITIO
    instituto.save()
    MonitorFuente.objects.update(estado=Estado.EXCLUIDO)
    equipo.post(URL_IMPORTAR)
    assert MonitorFuente.objects.count() == 1


# ---------------------------------------------------------------------
# Paridad de mensajes
# ---------------------------------------------------------------------
@pytest.mark.parametrize("caso", ["base", "caida", "excluida", "importar"])
def test_mismos_mensajes_que_la_web(equipo, cliente_admin, instituto, red,
                                    caso):
    una, otra = (
        MonitorFuente.objects.create(instituto=instituto, url=PAGINA).pk
        for _ in range(2)
    )
    if caso == "caida":
        red[PAGINA] = ERROR_SSL
    elif caso == "excluida":
        MonitorFuente.objects.update(estado=Estado.EXCLUIDO)
    accion = "importar" if caso == "importar" else "chequear"
    url = URL_IMPORTAR if caso == "importar" else url_chequear(una)

    api = equipo.post(url).json()
    if caso == "base":
        red.update(html(PAGINA, "<p>Inscripción abierta</p>"))
    web = cliente_admin.post(URL_WEB, {"accion": accion, "pk": otra})
    mensaje, = web.wsgi_request._messages
    assert (api.get("texto") or api["detail"]) == str(mensaje)
    assert mensaje.level_tag == (
        "success" if api.get("nivel") == "exito" else "warning"
    )
