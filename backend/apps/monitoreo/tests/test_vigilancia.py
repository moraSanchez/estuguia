"""Pruebas de la vigilancia de fuentes y del comando monitorear_fuentes
(RF16, RF17). No salen a la red: usan la ``SesionFalsa`` del scraping."""
from io import StringIO

import pytest

from django.core.management import call_command

from apps.catalogo.ingesta.scraping.cliente import ClienteEtico
from apps.catalogo.models import Instituto
from apps.catalogo.tests.red_falsa import (
    ERROR_SSL,
    RespuestaFalsa,
    SesionFalsa,
    robots,
)
from apps.monitoreo import vigilancia
from apps.monitoreo.models import AlertaCambio, CorridaMonitoreo, MonitorFuente
from apps.monitoreo.vigilancia import Resultado

SITIO = "https://instituto.example"
URL = f"{SITIO}/inscripcion"

PAGINA_V1 = """
<html><head><style>p{color:red}</style><script>var visitas=1;</script></head>
<body>
  <nav>Inicio | Carreras | Contacto</nav>
  <h1>Inscripción 2027</h1>
  <p>La inscripción abre el 1 de diciembre.</p>
  <p>Tecnicatura Superior en Análisis de Sistemas</p>
  <footer>© 2026 Instituto</footer>
</body></html>
"""
# Cambia la fecha de inscripción y el menú/pie (que se ignoran).
PAGINA_V2 = PAGINA_V1.replace("1 de diciembre", "15 de diciembre").replace(
    "Contacto", "Contactanos"
).replace("© 2026", "© 2027")
# Solo cambian partes que no son contenido relevante.
PAGINA_SOLO_RUIDO = PAGINA_V1.replace("visitas=1", "visitas=2").replace(
    "Contacto", "Escribinos"
)
# Cambio que no toca inscripciones ni bajas.
PAGINA_OTRO_CAMBIO = PAGINA_V1.replace(
    "<p>Tecnicatura Superior en Análisis de Sistemas</p>",
    "<p>Tecnicatura Superior en Análisis de Sistemas</p>"
    "<p>Nueva biblioteca en la sede central</p>",
)


class SesionRenovable(SesionFalsa):
    """Como ``SesionFalsa``, pero las páginas guardadas como texto se
    sirven con una respuesta nueva en cada pedido (el cuerpo de
    ``RespuestaFalsa`` se consume al leerlo)."""

    def get(self, url, timeout=None, stream=False):
        cuerpo = self.rutas.get(url)
        if isinstance(cuerpo, str):
            self.pedidos.append(url)
            return RespuestaFalsa(url, 200, cuerpo)
        return super().get(url, timeout=timeout, stream=stream)


class RedVariable:
    """Sesión falsa cuyo contenido se puede cambiar entre chequeos."""

    def __init__(self, pagina=PAGINA_V1):
        self.rutas = {**robots(SITIO), URL: pagina}
        self.sesion = SesionRenovable(self.rutas)

    def servir(self, pagina):
        self.rutas[URL] = pagina

    def caer(self, error=ERROR_SSL):
        self.rutas[URL] = error

    def cliente(self):
        # Cliente nuevo en cada corrida, como en el comando.
        return ClienteEtico(
            user_agent="ESTUGUIA-bot/1.0", demora=0, sesion=self.sesion,
            dormir=lambda s: None, reloj=lambda: 0.0,
        )


@pytest.fixture
def monitor(instituto):
    return MonitorFuente.objects.create(instituto=instituto, url=URL)


@pytest.fixture
def red():
    return RedVariable()


def chequear(monitor, red, **kwargs):
    resultado = vigilancia.chequear_fuente(monitor, red.cliente(), **kwargs)
    monitor.refresh_from_db()
    return resultado


# ---------------------------------------------------------------------
# Funciones puras
# ---------------------------------------------------------------------
class TextoYDiferenciaTests:
    def test_texto_relevante_sin_ruido(self):
        texto = vigilancia.texto_relevante(PAGINA_V1)
        assert texto.splitlines() == [
            "Inscripción 2027",
            "La inscripción abre el 1 de diciembre.",
            "Tecnicatura Superior en Análisis de Sistemas",
        ]

    def test_ruido_no_cambia_la_huella(self):
        assert vigilancia.huella(
            vigilancia.texto_relevante(PAGINA_V1)
        ) == vigilancia.huella(vigilancia.texto_relevante(PAGINA_SOLO_RUIDO))

    def test_resumen_con_lineas_agregadas_y_quitadas(self):
        resumen = vigilancia.resumir_diferencia(
            vigilancia.texto_relevante(PAGINA_V1),
            vigilancia.texto_relevante(PAGINA_V2),
        )
        assert resumen.splitlines() == [
            "1 línea(s) agregada(s), 1 quitada(s).",
            "+ La inscripción abre el 15 de diciembre.",
            "− La inscripción abre el 1 de diciembre.",
        ]

    def test_resumen_se_recorta(self):
        nuevo = "\n".join(f"Línea nueva {i}" for i in range(500))
        resumen = vigilancia.resumir_diferencia("", nuevo)
        assert len(resumen) <= vigilancia.MAX_RESUMEN
        assert resumen.endswith("…")

    @pytest.mark.parametrize("nuevo, prioridad", [
        ("Inscripción abierta hasta el 10/12", "alta"),
        ("Se cierra la carrera de Enfermería", "alta"),
        ("Nuevo taller de Enfermería", "media"),
        ("La carrera de Turismo se da de baja", "alta"),
        ("Cupos limitados", "alta"),
        ("Nueva biblioteca", "media"),
    ])
    def test_prioridad(self, nuevo, prioridad):
        assert vigilancia.prioridad_para("Hola", nuevo) == prioridad


# ---------------------------------------------------------------------
# Chequeo de una fuente
# ---------------------------------------------------------------------
@pytest.mark.django_db
class ChequeoTests:
    def test_primer_chequeo_guarda_base_sin_alerta(self, monitor, red):
        resultado = chequear(monitor, red)

        assert resultado.tipo == Resultado.BASE
        assert monitor.hash_ultimo
        assert "1 de diciembre" in monitor.texto_ultimo
        assert monitor.ultimo_chequeo is not None
        assert not AlertaCambio.objects.exists()

    def test_sin_cambios_no_crea_alerta(self, monitor, red):
        chequear(monitor, red)
        red.servir(PAGINA_SOLO_RUIDO)

        assert chequear(monitor, red).tipo == Resultado.SIN_CAMBIOS
        assert not AlertaCambio.objects.exists()
        assert monitor.ultimo_cambio is None

    def test_cambio_crea_alerta_con_extracto(self, monitor, red):
        chequear(monitor, red)
        hash_anterior = monitor.hash_ultimo
        red.servir(PAGINA_V2)

        resultado = chequear(monitor, red)

        assert resultado.tipo == Resultado.CAMBIO
        alerta = AlertaCambio.objects.get()
        assert resultado.alerta == alerta
        assert alerta.estado == AlertaCambio.Estado.PENDIENTE
        assert alerta.prioridad == AlertaCambio.Prioridad.ALTA
        assert "+ La inscripción abre el 15 de diciembre." in (
            alerta.resumen_diff
        )
        assert "− La inscripción abre el 1 de diciembre." in (
            alerta.resumen_diff
        )
        assert monitor.hash_ultimo != hash_anterior
        assert monitor.ultimo_cambio is not None

        # El mismo contenido otra vez no vuelve a alertar.
        assert chequear(monitor, red).tipo == Resultado.SIN_CAMBIOS
        assert AlertaCambio.objects.count() == 1

    def test_cambio_general_es_prioridad_media(self, monitor, red):
        chequear(monitor, red)
        red.servir(PAGINA_OTRO_CAMBIO)
        chequear(monitor, red)
        assert AlertaCambio.objects.get().prioridad == (
            AlertaCambio.Prioridad.MEDIA
        )

    def test_simular_no_guarda(self, monitor, red):
        resultado = chequear(monitor, red, guardar=False)
        assert resultado.tipo == Resultado.BASE
        assert monitor.hash_ultimo == ""
        assert monitor.ultimo_chequeo is None

    def test_caidas_repetidas_crean_una_sola_alerta(self, monitor, red):
        chequear(monitor, red)
        red.caer()

        for _ in range(2):
            assert chequear(monitor, red).tipo == Resultado.ERROR
        assert monitor.fallos_consecutivos == 2
        assert monitor.estado == MonitorFuente.Estado.ACTIVO
        assert not AlertaCambio.objects.exists()

        tercera = chequear(monitor, red)
        assert monitor.estado == MonitorFuente.Estado.CON_ERROR
        alerta = AlertaCambio.objects.get()
        assert tercera.alerta == alerta
        assert alerta.estado == AlertaCambio.Estado.ERROR_FUENTE
        assert "falló 3 veces seguidas" in alerta.resumen_diff
        assert "SSL" in monitor.ultimo_error or "certificate" in (
            monitor.ultimo_error
        )

        # Siguen las caídas: no se duplica la alerta.
        chequear(monitor, red)
        chequear(monitor, red)
        assert monitor.fallos_consecutivos == 5
        assert AlertaCambio.objects.count() == 1

    def test_recuperacion_reinicia_contador(self, monitor, red, settings):
        settings.MONITOREO_UMBRAL_FALLOS = 1
        chequear(monitor, red)
        red.caer()
        chequear(monitor, red)
        assert monitor.estado == MonitorFuente.Estado.CON_ERROR

        red.servir(PAGINA_V1)
        assert chequear(monitor, red).tipo == Resultado.SIN_CAMBIOS
        assert monitor.estado == MonitorFuente.Estado.ACTIVO
        assert monitor.fallos_consecutivos == 0
        assert monitor.ultimo_error == ""

    def test_http_500_cuenta_como_fallo(self, monitor, red):
        red.rutas[URL] = RespuestaFalsa(URL, 500, "error")
        resultado = chequear(monitor, red)
        assert resultado.tipo == Resultado.ERROR
        assert "HTTP 500" in resultado.detalle
        assert monitor.fallos_consecutivos == 1

    def test_robots_que_bloquea_cuenta_como_fallo(self, monitor, red):
        red.rutas.update(robots(SITIO, "User-agent: *\nDisallow: /\n"))
        resultado = chequear(monitor, red)
        assert resultado.tipo == Resultado.ERROR
        assert "robots.txt" in resultado.detalle

    def test_pagina_sin_texto_es_fallo(self, monitor, red):
        red.servir("<html><script>app()</script></html>")
        resultado = chequear(monitor, red)
        assert resultado.tipo == Resultado.ERROR
        assert "--renderizar" in resultado.detalle


# ---------------------------------------------------------------------
# Recorrida y sincronización
# ---------------------------------------------------------------------
@pytest.mark.django_db
class RecorridaTests:
    def test_una_fuente_caida_no_frena_la_corrida(self, instituto, red):
        otro = Instituto.objects.create(
            nombre="Otro Instituto", gestion=Instituto.Gestion.ESTATAL
        )
        caida = MonitorFuente.objects.create(
            instituto=otro, url="https://caido.example/"
        )
        sana = MonitorFuente.objects.create(instituto=instituto, url=URL)
        red.rutas["https://caido.example/robots.txt"] = ERROR_SSL

        corrida, totales = vigilancia.recorrer(
            [caida, sana], red.cliente()
        )

        assert totales.fuentes_revisadas == 2
        assert totales.errores == 1
        sana.refresh_from_db()
        assert sana.hash_ultimo
        corrida.refresh_from_db()
        assert corrida.finalizada_en is not None
        assert corrida.fuentes_revisadas == 2
        assert corrida.errores == 1
        assert corrida.origen == CorridaMonitoreo.Origen.COMANDO

    def test_error_inesperado_no_frena(self, monitor, red, monkeypatch):
        def explotar(*args, **kwargs):
            raise RuntimeError("bug")

        monkeypatch.setattr(vigilancia, "texto_relevante", explotar)
        _, totales = vigilancia.recorrer([monitor], red.cliente())
        assert totales.errores == 1
        assert "RuntimeError" in totales.chequeos[0][1].detalle

    def test_sincronizar_crea_las_que_faltan(self, instituto):
        instituto.sitio_web = SITIO
        instituto.save()
        excluido = Instituto.objects.create(
            nombre="Excluido", gestion=Instituto.Gestion.PRIVADA,
            sitio_web="https://excluido.example",
        )
        MonitorFuente.objects.create(
            instituto=excluido, url="https://excluido.example/viejo",
            estado=MonitorFuente.Estado.EXCLUIDO,
        )
        Instituto.objects.create(
            nombre="Sin web", gestion=Instituto.Gestion.ESTATAL
        )

        creados = vigilancia.sincronizar_monitores(Instituto.objects.all())

        assert [(m.instituto, m.url) for m in creados] == [
            (instituto, SITIO)
        ]
        # Idempotente.
        assert vigilancia.sincronizar_monitores(Instituto.objects.all()) == []


# ---------------------------------------------------------------------
# Comando monitorear_fuentes
# ---------------------------------------------------------------------
@pytest.mark.django_db
class ComandoTests:
    MODULO = "apps.monitoreo.management.commands.monitorear_fuentes"

    @pytest.fixture
    def parchear(self, monkeypatch, red):
        monkeypatch.setattr(
            f"{self.MODULO}.crear_cliente",
            lambda *args, **kwargs: red.cliente(),
        )
        return red

    def _correr(self, *args):
        salida = StringIO()
        call_command("monitorear_fuentes", *args, stdout=salida)
        return salida.getvalue()

    def test_sincroniza_chequea_y_alerta(self, parchear, instituto):
        instituto.sitio_web = URL
        instituto.save()

        salida = self._correr("--sincronizar")
        assert "1 fuente(s) nueva(s)." in salida
        assert "Primera versión guardada." in salida
        monitor = MonitorFuente.objects.get()
        assert monitor.hash_ultimo

        parchear.servir(PAGINA_V2)
        salida = self._correr()
        assert "Cambió" in salida
        assert "1 alerta(s) nueva(s)" in salida
        assert AlertaCambio.objects.get().prioridad == "alta"
        assert CorridaMonitoreo.objects.count() == 2

    def test_simular_no_guarda_nada(self, parchear, instituto):
        instituto.sitio_web = URL
        instituto.save()
        salida = self._correr("--sincronizar", "--simular")
        assert "Se crearían 1 fuente(s) nueva(s)." in salida
        assert not MonitorFuente.objects.exists()

        MonitorFuente.objects.create(instituto=instituto, url=URL)
        salida = self._correr("--simular")
        assert "Simulación: no se guardó ningún cambio." in salida
        assert MonitorFuente.objects.get().hash_ultimo == ""
        assert not CorridaMonitoreo.objects.exists()

    def test_filtra_por_cue_y_limite(self, parchear, instituto):
        instituto.cue = "0200026"
        instituto.save()
        otro = Instituto.objects.create(
            nombre="Otro", gestion=Instituto.Gestion.ESTATAL
        )
        elegido = MonitorFuente.objects.create(instituto=instituto, url=URL)
        MonitorFuente.objects.create(instituto=otro, url=URL)

        self._correr("--cue", "0200026")
        assert list(
            MonitorFuente.objects.exclude(hash_ultimo="")
        ) == [elegido]

        self._correr("--limite", "1")
        assert MonitorFuente.objects.exclude(hash_ultimo="").count() == 1

    def test_ignora_pausadas_y_excluidas(self, parchear, instituto):
        MonitorFuente.objects.create(
            instituto=instituto, url=URL,
            estado=MonitorFuente.Estado.PAUSADO,
        )
        assert "No hay fuentes activas" in self._correr()

    def test_fuente_caida_se_informa(self, parchear, monitor):
        parchear.caer()
        salida = self._correr()
        assert "! " in salida
        assert "1 con error" in salida
