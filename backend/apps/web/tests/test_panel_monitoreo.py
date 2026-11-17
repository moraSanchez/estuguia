"""Pestaña Monitoreo del panel del equipo (RF16, RF17, CU13)."""
import pytest

from django.urls import reverse

from apps.catalogo.ingesta.scraping.cliente import ClienteEtico
from apps.catalogo.models import Instituto
from apps.catalogo.tests.red_falsa import ERROR_SSL, SesionFalsa, html, robots
from apps.monitoreo.models import AlertaCambio, CorridaMonitoreo, MonitorFuente

pytestmark = pytest.mark.django_db

URL = "web:panel_monitoreo"
SITIO = "https://instituto.example"
PAGINA = f"{SITIO}/inscripcion"
Estado = AlertaCambio.Estado


@pytest.fixture
def monitor(instituto):
    return MonitorFuente.objects.create(instituto=instituto, url=PAGINA)


@pytest.fixture
def alerta(monitor):
    return AlertaCambio.objects.create(
        monitor=monitor,
        prioridad=AlertaCambio.Prioridad.ALTA,
        resumen_diff=(
            "1 línea(s) agregada(s), 1 quitada(s).\n"
            "+ Inscripción hasta el 15/12\n"
            "− Inscripción hasta el 1/12"
        ),
    )


@pytest.fixture
def red(monkeypatch):
    """Reemplaza el cliente del panel por uno con red falsa."""
    rutas = {**robots(SITIO), **html(PAGINA, "<p>Inscripción abierta</p>")}

    def cliente():
        return ClienteEtico(
            user_agent="ESTUGUIA-bot/1.0", demora=0,
            sesion=SesionFalsa(rutas), dormir=lambda s: None,
            reloj=lambda: 0.0,
        )

    monkeypatch.setattr("apps.web.views_monitoreo.cliente_monitoreo", cliente)
    return rutas


def _accion(client, accion, pk, **extra):
    return client.post(reverse(URL), {"accion": accion, "pk": pk, **extra})


def test_solo_equipo(client, estudiante, monitor):
    assert client.get(reverse(URL)).status_code == 302
    client.force_login(estudiante)
    assert client.get(reverse(URL)).url == reverse("web:inicio")
    assert _accion(client, "chequear", monitor.pk).url == reverse(
        "web:inicio"
    )
    monitor.refresh_from_db()
    assert monitor.ultimo_chequeo is None


def test_muestra_bandeja_fuentes_y_ultima_corrida(
    cliente_admin, alerta, monitor, administradora
):
    CorridaMonitoreo.objects.create(
        origen=CorridaMonitoreo.Origen.PANEL, lanzada_por=administradora,
        fuentes_revisadas=4, cambios=1,
    )
    respuesta = cliente_admin.get(reverse(URL))

    assert respuesta.status_code == 200
    contexto = respuesta.context
    assert list(contexto["alertas_pagina"]) == [alerta]
    assert contexto["alertas_pagina"][0].lineas == [
        ("nota", "1 línea(s) agregada(s), 1 quitada(s)."),
        ("agregada", "Inscripción hasta el 15/12"),
        ("quitada", "Inscripción hasta el 1/12"),
    ]
    assert list(contexto["fuentes"]) == [monitor]
    assert contexto["fuentes"][0].alertas_abiertas == 1
    assert contexto["corrida"].fuentes_revisadas == 4
    html_pagina = respuesta.content.decode()
    assert "Inscripción hasta el 15/12" in html_pagina
    assert "Chequear ahora" in html_pagina
    assert "Monitoreo" in html_pagina


def test_filtros_de_alertas(cliente_admin, alerta, monitor):
    revisada = AlertaCambio.objects.create(
        monitor=monitor, estado=Estado.REVISADA
    )
    respuesta = cliente_admin.get(reverse(URL), {"filtro": "revisadas"})
    assert list(respuesta.context["alertas_pagina"]) == [revisada]
    respuesta = cliente_admin.get(reverse(URL), {"filtro": "inventado"})
    assert respuesta.context["filtro"] == "abiertas"
    assert list(respuesta.context["alertas_pagina"]) == [alerta]


def test_filtro_de_fuentes(cliente_admin, monitor, instituto):
    con_error = MonitorFuente.objects.create(
        instituto=instituto, url=f"{SITIO}/otra",
        estado=MonitorFuente.Estado.CON_ERROR,
    )
    respuesta = cliente_admin.get(reverse(URL))
    # Las fuentes con error van primero.
    assert list(respuesta.context["fuentes"]) == [con_error, monitor]
    respuesta = cliente_admin.get(reverse(URL), {"fuentes": "con_error"})
    assert list(respuesta.context["fuentes"]) == [con_error]


def test_marcar_revisada(cliente_admin, alerta, administradora):
    respuesta = _accion(cliente_admin, "revisar", alerta.pk)
    assert respuesta.status_code == 302
    alerta.refresh_from_db()
    assert alerta.estado == Estado.REVISADA
    assert alerta.revisada_por == administradora


def test_descartar_exige_motivo(cliente_admin, alerta, administradora):
    _accion(cliente_admin, "descartar", alerta.pk, motivo="   ")
    alerta.refresh_from_db()
    assert alerta.estado == Estado.PENDIENTE

    _accion(cliente_admin, "descartar", alerta.pk,
            motivo="Solo cambió una noticia")
    alerta.refresh_from_db()
    assert alerta.estado == Estado.DESCARTADA
    assert alerta.motivo_descarte == "Solo cambió una noticia"
    assert alerta.revisada_por == administradora

    # Una alerta cerrada no se vuelve a tocar.
    _accion(cliente_admin, "revisar", alerta.pk)
    alerta.refresh_from_db()
    assert alerta.estado == Estado.DESCARTADA


def test_chequear_ahora_guarda_base_y_registra_corrida(
    cliente_admin, monitor, red, administradora
):
    respuesta = _accion(cliente_admin, "chequear", monitor.pk)

    assert respuesta.status_code == 302
    monitor.refresh_from_db()
    assert monitor.hash_ultimo
    assert "Inscripción abierta" in monitor.texto_ultimo
    corrida = CorridaMonitoreo.objects.get()
    assert corrida.origen == CorridaMonitoreo.Origen.PANEL
    assert corrida.lanzada_por == administradora
    assert corrida.fuentes_revisadas == 1


def test_chequear_ahora_detecta_cambio(cliente_admin, monitor, red):
    _accion(cliente_admin, "chequear", monitor.pk)
    red.update(html(PAGINA, "<p>Inscripción cerrada</p>"))

    respuesta = _accion(cliente_admin, "chequear", monitor.pk)

    alerta = AlertaCambio.objects.get()
    assert alerta.estado == Estado.PENDIENTE
    assert "+ Inscripción cerrada" in alerta.resumen_diff
    mensajes = [str(m) for m in respuesta.wsgi_request._messages]
    assert any("Se detectó un cambio" in m for m in mensajes)


def test_chequear_ahora_fuente_caida(cliente_admin, monitor, red, settings):
    settings.MONITOREO_UMBRAL_FALLOS = 1
    red[PAGINA] = ERROR_SSL

    respuesta = _accion(cliente_admin, "chequear", monitor.pk)

    monitor.refresh_from_db()
    assert monitor.estado == MonitorFuente.Estado.CON_ERROR
    assert AlertaCambio.objects.get().estado == Estado.ERROR_FUENTE
    mensajes = [str(m) for m in respuesta.wsgi_request._messages]
    assert any("No se pudo acceder" in m for m in mensajes)


def test_chequear_fuente_excluida_no_hace_nada(cliente_admin, monitor, red):
    monitor.estado = MonitorFuente.Estado.EXCLUIDO
    monitor.save()
    _accion(cliente_admin, "chequear", monitor.pk)
    monitor.refresh_from_db()
    assert monitor.ultimo_chequeo is None
    assert not CorridaMonitoreo.objects.exists()


def test_accion_invalida(cliente_admin, alerta):
    respuesta = _accion(cliente_admin, "borrar", alerta.pk)
    assert respuesta.status_code == 302
    assert AlertaCambio.objects.filter(pk=alerta.pk).exists()
    assert _accion(cliente_admin, "revisar", "x").status_code == 302


def test_tarjeta_del_panel_lleva_al_monitoreo(cliente_admin):
    html_panel = cliente_admin.get(reverse("web:panel")).content.decode()
    assert reverse(URL) in html_panel
    assert "/admin/monitoreo/" not in html_panel


def test_sin_textos_tecnicos(cliente_admin, monitor):
    html_pagina = cliente_admin.get(reverse(URL)).content.decode()
    assert "manage.py" not in html_pagina
    assert "--sincronizar" not in html_pagina
    assert "Importar sitios de institutos" in html_pagina


def test_estado_vacio_ofrece_importar(cliente_admin):
    html_pagina = cliente_admin.get(reverse(URL)).content.decode()
    assert "Todavía no hay sitios vigilados." in html_pagina
    assert 'value="importar"' in html_pagina


def test_filtros_de_fuentes_con_etiquetas_cortas(cliente_admin):
    respuesta = cliente_admin.get(reverse(URL))
    assert respuesta.context["estados_fuente"] == [
        ("activo", "Activos"),
        ("pausado", "Pausados"),
        ("con_error", "Con error"),
        ("excluido", "Excluidos"),
    ]
    assert "Excluido (a" not in respuesta.content.decode()


def test_importar_sitios(cliente_admin, instituto):
    instituto.sitio_web = SITIO
    instituto.save()
    Instituto.objects.create(
        nombre="Sin web", gestion=Instituto.Gestion.ESTATAL
    )

    respuesta = _accion(cliente_admin, "importar", "")

    assert respuesta.status_code == 302
    assert list(MonitorFuente.objects.values_list("url", flat=True)) == [
        SITIO
    ]
    mensajes = [str(m) for m in respuesta.wsgi_request._messages]
    assert any("Se agregaron 1 sitio(s)" in m for m in mensajes)

    respuesta = _accion(cliente_admin, "importar", "")
    assert MonitorFuente.objects.count() == 1
    mensajes = [str(m) for m in respuesta.wsgi_request._messages]
    assert any("No había sitios nuevos" in m for m in mensajes)


def test_importar_solo_equipo(client, estudiante, instituto):
    instituto.sitio_web = SITIO
    instituto.save()
    client.force_login(estudiante)
    assert _accion(client, "importar", "").url == reverse("web:inicio")
    assert not MonitorFuente.objects.exists()
