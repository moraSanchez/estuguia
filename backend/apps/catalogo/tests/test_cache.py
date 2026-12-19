"""Caché de datos públicos y cantidad de consultas por pantalla."""
from datetime import date

import pytest
from rest_framework.test import APIClient

from django.core.cache import cache, caches
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.catalogo import selectors
from apps.catalogo.models import (
    AreaEstudio,
    Carrera,
    Instituto,
    Localidad,
    OfertaSede,
    Sede,
)
from apps.estadisticas import reporte
from apps.estadisticas import selectors as estadisticas
from apps.interacciones.models import Favorito, Lead
from apps.web.forms import PublicacionForm

pytestmark = pytest.mark.django_db


@pytest.fixture
def con_cache(settings):
    settings.CATALOGO_CACHE_SEGUNDOS = 300
    settings.LISTAS_CACHE_SEGUNDOS = 3600
    caches["catalogo"].clear()
    yield
    caches["catalogo"].clear()


@pytest.fixture
def crear(fuente):
    """Crea ``n`` carreras publicadas, cada una con su instituto y área."""

    def _crear(n, prefijo="Carrera", instituto=None, area=None):
        carreras = []
        for i in range(n):
            nombre = f"{prefijo} {i}"
            localidad = Localidad.objects.create(
                nombre=nombre, partido="Morón", provincia="Buenos Aires"
            )
            dueno = instituto or Instituto.objects.create(
                nombre=f"Instituto {nombre}",
                gestion=Instituto.Gestion.ESTATAL,
            )
            carrera = Carrera.objects.create(
                instituto=dueno,
                area=area or AreaEstudio.objects.create(
                    nombre=f"Área {nombre}", codigo_riasec="S"
                ),
                nombre=nombre, titulo=nombre, duracion_anios=3,
                fuente=fuente, estado=Carrera.Estado.PUBLICADA,
                verificado_en=timezone.now(),
            )
            OfertaSede.objects.create(
                carrera=carrera,
                sede=Sede.objects.create(
                    instituto=dueno, direccion=nombre, localidad=localidad
                ),
                modalidad=OfertaSede.Modalidad.PRESENCIAL,
            )
            carreras.append(carrera)
        return carreras

    return _crear


@pytest.fixture
def api(estudiante):
    cliente = APIClient()
    cliente.force_authenticate(user=estudiante)
    return cliente


def consultas(funcion):
    with CaptureQueriesContext(connection) as capturadas:
        funcion()
    return len(capturadas)


class CacheTests:
    def test_la_segunda_lectura_no_va_a_la_base(
        self, con_cache, crear, django_assert_num_queries
    ):
        crear(2)

        def leer():
            return (
                selectors.areas_con_publicadas(),
                selectors.total_publicadas(),
                selectors.carreras_destacadas(),
                selectors.opciones_comunidad(),
                selectors.opciones_perfil(),
                estadisticas.mas_guardadas_semana(),
                estadisticas.en_tendencia(),
            )

        primera = leer()
        with django_assert_num_queries(0):
            segunda = leer()
            # Lo que muestran las tarjetas también viene cargado.
            [(c.instituto.nombre, c.area.nombre) for c in segunda[2]]
        assert segunda == primera
        assert segunda[1] == 2

    def test_con_cero_segundos_lee_siempre_de_la_base(self, crear):
        assert selectors.total_publicadas() == 0
        crear(1)
        assert selectors.total_publicadas() == 1

    def test_cada_zona_tiene_su_ranking(self, con_cache, settings, crear):
        settings.ESTADISTICAS_UMBRAL_MINIMO = 1
        moron = estadisticas.Zona(nombre="Morón", partido="Morón")
        lanus = estadisticas.Zona(nombre="Lanús", partido="Lanús")
        carrera = crear(1)[0]
        reporte.EventoUso.objects.create(
            tipo="vista_carrera", carrera=carrera,
            instituto=carrera.instituto, fecha=timezone.now(),
            dia=timezone.localdate(), visitante="v1",
        )
        for _ in range(2):  # sin caché y con caché
            assert estadisticas.en_tendencia(moron) == [carrera]
            assert estadisticas.en_tendencia(lanus) == []

    def test_modificar_lo_leido_no_cambia_la_cache(self, con_cache, crear):
        crear(1)
        selectors.carreras_destacadas()[0].nombre = "Otro"
        assert selectors.carreras_destacadas()[0].nombre == "Carrera 0"

    def test_no_borra_los_limites_de_intentos(self, con_cache):
        cache.set("intentos", 3)
        selectors.total_publicadas()
        caches["catalogo"].clear()
        assert cache.get("intentos") == 3
        cache.delete("intentos")


class FormularioComunidadTests:
    def test_muestra_lo_mismo_con_y_sin_cache(
        self, crear, settings, django_assert_num_queries
    ):
        crear(2)
        Instituto.objects.create(
            nombre="Sin oferta", gestion=Instituto.Gestion.PRIVADA
        )
        # Como lo arma Django solo, con las consultas del formulario.
        normal = PublicacionForm()
        for nombre in ("instituto", "carrera"):
            campo = normal.fields[nombre]
            campo.queryset = campo.queryset
        esperado = str(normal["instituto"]) + str(normal["carrera"])

        settings.LISTAS_CACHE_SEGUNDOS = 60
        caches["catalogo"].clear()
        PublicacionForm()
        with django_assert_num_queries(0):
            form = PublicacionForm()
            html = str(form["instituto"]) + str(form["carrera"])
        caches["catalogo"].clear()
        assert html == esperado
        assert html.count("data-con-oferta") == 2

    def test_al_enviar_valida_contra_la_base(self, con_cache, crear):
        vieja = crear(1)[0]
        PublicacionForm()  # deja las opciones en la caché
        vieja.estado = Carrera.Estado.DADA_DE_BAJA
        vieja.save(update_fields=["estado"])
        nueva = crear(1, "Nueva")[0]

        def enviar(carrera):
            return PublicacionForm({
                "tipo": "consulta", "categoria": "cursada", "titulo": "Hola",
                "texto": "¿Cómo se cursa?", "relacion": "aspirante",
                "carrera": carrera.pk,
            })

        assert "carrera" in enviar(vieja).errors
        assert "carrera" not in enviar(nueva).errors


class ConsultasConstantesTests:
    """Más filas no suman consultas (N+1)."""

    @pytest.mark.parametrize("ruta", [
        "api:cuenta:consultas", "api:cuenta:solicitudes",
        "api:cuenta:favoritos",
    ])
    def test_mi_cuenta(self, api, estudiante, crear, ruta):
        url = reverse(ruta)

        def sumar(n, prefijo):
            for carrera in crear(n, prefijo):
                Lead.objects.create(
                    usuario=estudiante, carrera=carrera,
                    consentimiento_en=timezone.now(),
                    estado=Lead.Estado.ENVIADO,
                )
                Favorito.objects.create(usuario=estudiante, carrera=carrera)

        sumar(1, "A")
        antes = consultas(lambda: api.get(url))
        sumar(5, "B")
        assert consultas(lambda: api.get(url)) == antes
        assert len(api.get(url).data) == 6

    def test_buscador_trae_las_sedes_en_una_consulta(self, crear, api):
        crear(3)
        with CaptureQueriesContext(connection) as capturadas:
            respuesta = api.get(reverse("api:catalogo:carrera-list"))
        assert respuesta.data["results"][0]["localidades"] == ["Carrera 0"]
        con_sedes = [
            q for q in capturadas.captured_queries
            if 'FROM "oferta_sede"' in q["sql"] or 'FROM "sede"' in q["sql"]
            or 'FROM "localidad"' in q["sql"]
        ]
        assert len(con_sedes) == 1

    def test_reporte_del_instituto(self, crear, area):
        propio = crear(1, "Propia")[0].instituto
        crear(3, "Otra", area=area)

        def armar():
            return reporte.reporte_institucional(
                propio, hoy=date(2026, 12, 1)
            )

        crear(1, "Mía", instituto=propio, area=area)
        antes = consultas(armar)
        crear(4, "Más", instituto=propio, area=area)
        assert consultas(armar) == antes
        filas = {f.carrera.nombre: f for f in armar().carreras}
        assert filas["Mía 0"].instituciones_comparadas == 3
        assert filas["Mía 0"].promedio_zona == 0
        # Nadie más dicta su área: no hay con qué comparar.
        assert filas["Propia 0"].promedio_zona is None
