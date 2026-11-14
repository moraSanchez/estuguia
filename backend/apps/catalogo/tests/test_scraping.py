"""Pruebas del cliente ético, los extractores y el guardado de carreras."""
from datetime import date
from decimal import Decimal
from io import StringIO

import pytest

from django.core.management import call_command

from apps.catalogo.ingesta.scraping import guardado
from apps.catalogo.ingesta.scraping.catalogos.caba_profesorados import (
    entradas_en_html,
)
from apps.catalogo.ingesta.scraping.cliente import (
    BloqueadoPorRobots,
    ClienteEtico,
    ErrorDeAcceso,
    RobotsIlegible,
)
from apps.catalogo.ingesta.scraping.extractores.sitio_generico import (
    ExtractorSitioGenerico,
    carreras_en_html,
    nombre_de_carrera,
    unir_titulos,
)
from apps.catalogo.ingesta.scraping.modelos import CarreraDetectada
from apps.catalogo.models import Carrera
from apps.trazabilidad.models import Auditoria, FuenteDato

from .red_falsa import ERROR_SSL, RespuestaFalsa, SesionFalsa, html, robots

SITIO = "https://instituto.example"


def cliente_con(rutas, demora=0):
    esperas = []
    cliente = ClienteEtico(
        user_agent="ESTUGUIA-bot/1.0", demora=demora,
        sesion=SesionFalsa(rutas), dormir=esperas.append,
        reloj=lambda: 0.0,
    )
    return cliente, esperas


# ---------------------------------------------------------------------
# Cliente ético
# ---------------------------------------------------------------------
class ClienteEticoTests:
    def test_respeta_disallow(self):
        cliente, _ = cliente_con({
            **robots(SITIO, "User-agent: *\nDisallow: /privado/\n"),
            **html(f"{SITIO}/", "<p>hola</p>"),
        })
        assert cliente.obtener(f"{SITIO}/").html == "<p>hola</p>"
        with pytest.raises(BloqueadoPorRobots):
            cliente.obtener(f"{SITIO}/privado/x")

    def test_robots_403_bloquea_todo(self):
        cliente, _ = cliente_con(robots(SITIO, "prohibido", estado=403))
        with pytest.raises(BloqueadoPorRobots):
            cliente.obtener(f"{SITIO}/")

    def test_robots_404_permite(self):
        cliente, _ = cliente_con(html(f"{SITIO}/", "<p>ok</p>"))
        assert cliente.obtener(f"{SITIO}/").html == "<p>ok</p>"

    def test_robots_ilegible_por_ssl(self):
        cliente, _ = cliente_con({f"{SITIO}/robots.txt": ERROR_SSL})
        with pytest.raises(RobotsIlegible, match="certificado SSL"):
            cliente.obtener(f"{SITIO}/")

    def test_respeta_bot_especifico(self):
        cliente, _ = cliente_con({
            **robots(SITIO, "User-agent: ESTUGUIA-bot\nDisallow: /\n"),
            **html(f"{SITIO}/", "<p>x</p>"),
        })
        with pytest.raises(BloqueadoPorRobots):
            cliente.obtener(f"{SITIO}/")

    def test_espera_entre_pedidos_al_mismo_sitio(self):
        cliente, esperas = cliente_con({
            **robots(SITIO, "User-agent: *\nCrawl-delay: 5\n"),
            **html(f"{SITIO}/a", "<p>a</p>"),
            **html(f"{SITIO}/b", "<p>b</p>"),
        }, demora=2)
        cliente.obtener(f"{SITIO}/a")
        cliente.obtener(f"{SITIO}/b")
        # Gana el Crawl-delay del sitio (5) sobre la demora propia (2).
        assert esperas and max(esperas) == 5

    def test_solo_html(self):
        cliente, _ = cliente_con({
            **robots(SITIO),
            f"{SITIO}/plan.pdf": RespuestaFalsa(
                f"{SITIO}/plan.pdf", 200, "%PDF", "application/pdf"
            ),
        })
        with pytest.raises(ErrorDeAcceso, match="no es HTML"):
            cliente.obtener(f"{SITIO}/plan.pdf")

    def test_esquema_no_permitido(self):
        cliente, _ = cliente_con({})
        with pytest.raises(ErrorDeAcceso):
            cliente.obtener("file:///etc/passwd")

    def test_error_http(self):
        cliente, _ = cliente_con({
            **robots(SITIO), **html(f"{SITIO}/x", "error", estado=500),
        })
        with pytest.raises(ErrorDeAcceso, match="HTTP 500"):
            cliente.obtener(f"{SITIO}/x")


# ---------------------------------------------------------------------
# Extractor genérico
# ---------------------------------------------------------------------
PAGINA_INICIO = """
<html><body>
<nav><a href="/carreras">Nuestras carreras</a> <a href="/contacto">Contacto</a>
<a href="https://otro.example/carreras">Externo</a>
<a href="/plan.pdf">Plan de estudios carrera (PDF)</a></nav>
<h2>Tecnicatura Superior en Análisis de Sistemas</h2>
<script>var x = "Profesorado de Mentira en JavaScript";</script>
<p>Inscripciones abiertas</p>
</body></html>
"""
PAGINA_CARRERAS = """
<html><body><ul>
<li><a href="/c/1">Tecnicatura Superior en ANÁLISIS DE SISTEMAS</a>
(3 años)</li>
<li>Profesorado de Educación Primaria: inscripción 2027</li>
<li>Técnico Superior en Análisis de Sistemas</li>
<li>Técnica Superior en Turismo - 2 años y medio</li>
<li>Tecnicatura</li>
<li>Nuestra institución forma profesionales desde 1990 con carreras como
la Tecnicatura en Enfermería, el Profesorado de Inglés y muchas más
propuestas pensadas para vos y tu futuro profesional en la región.</li>
</ul></body></html>
"""


class ExtractorGenericoTests:
    @pytest.mark.parametrize("texto, esperado", [
        ("Tecnicatura Superior en Enfermería (3 años)",
         "Tecnicatura Superior en Enfermería"),
        ("Profesorado de Educación Inicial: inscripciones",
         "Profesorado de Educación Inicial"),
        ("Técnico/a Superior en Gastronomía", "Técnico/a Superior en "
         "Gastronomía"),
        ("Traductorado Público de Inglés", None),  # no sigue con en/de
        ("Traductorado de Inglés", "Traductorado de Inglés"),
        ("Inscripciones abiertas", None),
        ("Tecnicatura", None),
        ("Licenciatura en Psicología", None),  # universitaria
    ])
    def test_nombre_de_carrera(self, texto, esperado):
        assert nombre_de_carrera(texto) == esperado

    def test_ignora_scripts(self):
        nombres = {c.nombre for c in carreras_en_html(PAGINA_INICIO, SITIO)}
        assert nombres == {"Tecnicatura Superior en Análisis de Sistemas"}

    def test_recorre_el_sitio_y_une_titulos(self):
        cliente, _ = cliente_con({
            **robots(SITIO),
            **html(SITIO, PAGINA_INICIO),
            **html(f"{SITIO}/carreras", PAGINA_CARRERAS),
        })
        resultado = ExtractorSitioGenerico().extraer(cliente, SITIO)

        assert resultado.paginas_visitadas == [SITIO, f"{SITIO}/carreras"]
        por_nombre = {c.nombre: c for c in resultado.carreras}
        assert set(por_nombre) == {
            "Tecnicatura Superior en Análisis de Sistemas",
            "Profesorado de Educación Primaria",
            "Técnica Superior en Turismo",
        }
        sistemas = por_nombre["Tecnicatura Superior en Análisis de Sistemas"]
        assert sistemas.duracion_anios == Decimal("3")
        assert sistemas.titulo == "Técnico Superior en Análisis de Sistemas"
        assert por_nombre["Técnica Superior en Turismo"].titulo == ""
        # No siguió enlaces externos, PDF ni páginas sin relación.
        pedidos = cliente.sesion.pedidos
        assert f"{SITIO}/contacto" not in pedidos
        assert f"{SITIO}/plan.pdf" not in pedidos
        assert not any("otro.example" in p for p in pedidos)

    def test_une_titulo_sin_superior_y_con_errata(self):
        # Caso real (ias.org.ar): la carrera no dice "Superior" y el
        # título tiene una errata; sigue siendo la misma carrera.
        carreras = [
            CarreraDetectada(
                "Tecnicatura en Administracion de los Recursos Humanos",
                f"{SITIO}/",
            ),
            CarreraDetectada("Tecnicatura en Marketing", f"{SITIO}/"),
            CarreraDetectada(
                "Técnico Superior en Adminstración de los Recursos Humanos",
                f"{SITIO}/rrhh", Decimal("3"),
            ),
            CarreraDetectada("Técnico Superior en Marketing", f"{SITIO}/mk"),
            CarreraDetectada("Técnico Superior en Gastronomía", f"{SITIO}/g"),
        ]

        unidas = {c.nombre: c for c in unir_titulos(carreras)}

        assert set(unidas) == {
            "Tecnicatura en Administracion de los Recursos Humanos",
            "Tecnicatura en Marketing",
            # Sin tecnicatura equivalente: queda como carrera.
            "Técnico Superior en Gastronomía",
        }
        rrhh = unidas["Tecnicatura en Administracion de los Recursos Humanos"]
        assert rrhh.titulo == (
            "Técnico Superior en Adminstración de los Recursos Humanos"
        )
        assert rrhh.duracion_anios == Decimal("3")
        assert unidas["Tecnicatura en Marketing"].titulo == (
            "Técnico Superior en Marketing"
        )

    def test_respeta_el_maximo_de_paginas(self):
        cliente, _ = cliente_con({
            **robots(SITIO),
            **html(SITIO, PAGINA_INICIO),
            **html(f"{SITIO}/carreras", PAGINA_CARRERAS),
        })
        resultado = ExtractorSitioGenerico().extraer(
            cliente, SITIO, max_paginas=1
        )
        assert resultado.paginas_visitadas == [SITIO]

    def test_sitio_bloqueado(self):
        cliente, _ = cliente_con(robots(SITIO, "User-agent: *\n"
                                        "Disallow: /\n"))
        resultado = ExtractorSitioGenerico().extraer(cliente, SITIO)
        assert resultado.carreras == []
        assert "robots.txt" in resultado.errores[0]


# ---------------------------------------------------------------------
# Catálogo oficial de CABA
# ---------------------------------------------------------------------
PAGINA_CABA = """
<div><p>Las instituciones que dictan los <strong>Profesorados de
Lenguas Extranjeras</strong> son:</p>
<ul><li><a href="https://mapa.example">IES en Lenguas Vivas «Juan Ramón
Fernández»</a></li><li>ENS N.° 1 en Lenguas Vivas</li></ul>
<p>Las instituciones que dictan el <strong>Profesorado de Educación
Física</strong> son:</p>
<ul><li>ISEF N.° 1 «Dr. Enrique Romero Brest»</li></ul></div>
"""


class CatalogoCabaTests:
    def test_lee_institutos_por_categoria(self):
        entradas = entradas_en_html(PAGINA_CABA, "https://caba.example")
        assert [(e.categoria, e.instituto) for e in entradas] == [
            ("Profesorados de Lenguas Extranjeras",
             "IES en Lenguas Vivas «Juan Ramón Fernández»"),
            ("Profesorados de Lenguas Extranjeras",
             "ENS N.° 1 en Lenguas Vivas"),
            ("Profesorado de Educación Física",
             "ISEF N.° 1 «Dr. Enrique Romero Brest»"),
        ]
        # La página no nombra carreras concretas: no se inventan.
        assert all(e.carrera is None for e in entradas)


# ---------------------------------------------------------------------
# Guardado y comandos
# ---------------------------------------------------------------------
@pytest.mark.django_db
class GuardadoTests:
    def test_crea_borradores_con_fuente_y_auditoria(self, instituto):
        detectadas = [
            CarreraDetectada("Tecnicatura en Turismo", f"{SITIO}/carreras",
                             Decimal("2.5")),
            CarreraDetectada(
                "Tecnicatura Superior en Enfermería", f"{SITIO}/enf",
                titulo="Técnico Superior en Enfermería",
            ),
        ]
        resumen = guardado.guardar_carreras(
            instituto, detectadas, fecha=date(2026, 11, 14)
        )

        assert len(resumen.creadas) == 2
        turismo = Carrera.objects.get(nombre="Tecnicatura en Turismo")
        assert turismo.estado == Carrera.Estado.BORRADOR
        assert turismo.area is None
        assert turismo.duracion_anios == Decimal("2.5")
        assert turismo.fuente.tipo == FuenteDato.Tipo.SITIO_WEB_OFICIAL
        assert turismo.fuente.url_o_documento == f"{SITIO}/carreras"
        assert turismo.fuente.fecha_obtencion == date(2026, 11, 14)
        assert Carrera.objects.get(
            nombre="Tecnicatura Superior en Enfermería"
        ).titulo == "Técnico Superior en Enfermería"
        assert Auditoria.objects.filter(
            entidad="catalogo.Carrera", entidad_id=turismo.pk,
            admin__isnull=True, fuente=turismo.fuente,
        ).exists()

    def test_no_duplica_ni_modifica_las_existentes(self, carrera):
        carrera.estado = Carrera.Estado.PUBLICADA
        carrera.save()
        detectada = CarreraDetectada("ANALISTA DE SISTEMAS", f"{SITIO}/x")

        resumen = guardado.guardar_carreras(
            carrera.instituto, [detectada], fecha=date(2026, 11, 14)
        )

        assert resumen.creadas == []
        assert resumen.existentes == ["ANALISTA DE SISTEMAS"]
        carrera.refresh_from_db()
        assert carrera.estado == Carrera.Estado.PUBLICADA

    def test_buscar_instituto(self, instituto):
        instituto.cue = "0200026"
        instituto.save()
        assert guardado.buscar_instituto("x", cue="0200026") == instituto
        assert guardado.buscar_instituto("INSTITUTO DE PRUEBA") == instituto
        assert guardado.buscar_instituto("Instituto de Prueva") == instituto
        assert guardado.buscar_instituto("Escuela de Música") is None


@pytest.mark.django_db
class ComandosScrapingTests:
    def _parchear_cliente(self, monkeypatch, modulo, rutas):
        cliente, _ = cliente_con(rutas)
        monkeypatch.setattr(
            f"apps.catalogo.management.commands.{modulo}.crear_cliente",
            lambda *args, **kwargs: cliente,
        )

    def test_raspar_carreras_institutos(self, monkeypatch, instituto):
        instituto.sitio_web = SITIO
        instituto.save()
        self._parchear_cliente(monkeypatch, "raspar_carreras_institutos", {
            **robots(SITIO),
            **html(SITIO, PAGINA_INICIO),
            **html(f"{SITIO}/carreras", PAGINA_CARRERAS),
        })
        salida = StringIO()

        call_command("raspar_carreras_institutos", stdout=salida)

        assert Carrera.objects.filter(
            instituto=instituto, estado=Carrera.Estado.BORRADOR
        ).count() == 3
        assert "3 carrera(s) nueva(s) en borrador" in salida.getvalue()

        # Una segunda pasada no duplica.
        call_command("raspar_carreras_institutos", stdout=StringIO())
        assert Carrera.objects.filter(instituto=instituto).count() == 3

    def test_raspar_carreras_simular(self, monkeypatch, instituto):
        instituto.sitio_web = SITIO
        instituto.save()
        self._parchear_cliente(monkeypatch, "raspar_carreras_institutos", {
            **robots(SITIO), **html(SITIO, PAGINA_INICIO),
        })
        salida = StringIO()
        call_command("raspar_carreras_institutos", "--simular",
                     stdout=salida)
        assert "Tecnicatura Superior en Análisis de Sistemas" in (
            salida.getvalue()
        )
        assert not Carrera.objects.exists()

    def test_sin_institutos_con_sitio(self):
        salida = StringIO()
        call_command("raspar_carreras_institutos", stdout=salida)
        assert "No hay institutos con sitio web" in salida.getvalue()

    def test_raspar_catalogos_concilia(self, monkeypatch, instituto):
        instituto.nombre = "ENS N.° 1 en Lenguas Vivas"
        instituto.save()
        from apps.catalogo.ingesta.scraping.catalogos import CATALOGOS
        url = CATALOGOS["caba-profesorados"].url
        origen = "https://buenosaires.gob.ar"
        self._parchear_cliente(monkeypatch, "raspar_catalogos", {
            **robots(origen), **html(url, PAGINA_CABA),
        })
        salida = StringIO()

        call_command("raspar_catalogos", "--catalogo", "caba-profesorados",
                     stdout=salida)

        texto = salida.getvalue()
        assert "3 entrada(s): 1 con instituto en la base, 2 sin" in texto
        assert "ISEF N.° 1" in texto
        assert not Carrera.objects.exists()

    def test_listar_catalogos(self):
        salida = StringIO()
        call_command("raspar_catalogos", "--listar", stdout=salida)
        assert "caba-profesorados" in salida.getvalue()
