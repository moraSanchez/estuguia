"""Puntaje RIASEC, cruce con el catálogo y devolución (IA y respaldo)."""
from unittest import mock

import pytest

from django.core.management import call_command

from apps.catalogo.models import AreaEstudio, Carrera, OfertaSede
from apps.vocacional import ia, riasec
from apps.vocacional.banco_preguntas import PREGUNTAS
from apps.vocacional.ia import gemini
from apps.vocacional.ia.contexto import Preferencias, limpiar_texto
from apps.vocacional.models import TestPregunta

pytestmark = pytest.mark.django_db

PUNTAJES_SOCIAL = {"R": 10, "I": 60, "A": 20, "S": 90, "E": 30, "C": 20}


def test_banco_de_24_preguntas_y_comando_idempotente():
    assert len(PREGUNTAS) == 24
    cantidades = {d: [p[0] for p in PREGUNTAS].count(d) for d in riasec.ORDEN}
    assert cantidades == {d: 4 for d in riasec.ORDEN}
    call_command("cargar_preguntas_test")
    call_command("cargar_preguntas_test")
    assert TestPregunta.objects.filter(version=1, activa=True).count() == 24


def test_puntaje_fijo_y_codigo():
    dims = [d for d, _ in PREGUNTAS]
    valores = [5 if d == "S" else 4 if d == "A" else 1 for d in dims]
    perfil = riasec.calcular_perfil(dims, valores)
    assert perfil.puntajes["S"] == 100
    assert perfil.puntajes["A"] == 75
    assert perfil.puntajes["R"] == 0
    assert perfil.codigo == "SA"  # la tercera está lejos: código de 2
    # A iguales respuestas, igual resultado.
    assert riasec.calcular_perfil(dims, valores) == perfil


def test_respuesta_fuera_de_escala():
    with pytest.raises(ValueError):
        riasec.calcular_perfil(["R"], [6])


def test_areas_y_carreras_reales(instituto, fuente):
    salud = AreaEstudio.objects.create(nombre="Salud y Bienestar",
                                       codigo_riasec="SI")
    AreaEstudio.objects.create(nombre="Industria y Técnica",
                               codigo_riasec="RI")
    enfermeria = Carrera.objects.create(
        instituto=instituto, nombre="Tecnicatura Superior en Enfermería",
        fuente=fuente,
    )
    perfil = riasec.perfil_desde_puntajes(PUNTAJES_SOCIAL)
    primera = riasec.recomendar(perfil)[0]
    assert primera.area == salud
    # Sin área asignada, se vincula por palabras clave como referencia.
    assert primera.carreras == [enfermeria]
    assert primera.carreras[0].publicada is False


def test_limpiar_texto_quita_datos_personales():
    texto = limpiar_texto("Escribime a luna@mail.com o al 11 5555-1234")
    assert "luna@mail.com" not in texto
    assert "5555" not in texto


def _contexto(instituto, fuente):
    area = AreaEstudio.objects.create(nombre="Salud y Bienestar",
                                      codigo_riasec="SI")
    carrera = Carrera.objects.create(
        instituto=instituto, nombre="Enfermería", fuente=fuente, area=area
    )
    perfil = riasec.perfil_desde_puntajes(PUNTAJES_SOCIAL)
    contexto = ia.Contexto.armar(perfil, Preferencias(gusta="cuidar gente"))
    return contexto, area, carrera


def test_respaldo_sin_clave(settings, instituto, fuente):
    settings.GEMINI_API_KEY = ""
    contexto, area, carrera = _contexto(instituto, fuente)
    devolucion = ia.generar_devolucion(contexto)
    assert not devolucion.es_ia
    assert devolucion.areas[0]["area_id"] == area.pk
    assert devolucion.carreras[0]["carrera_id"] == carrera.pk


def test_gemini_descarta_carreras_inventadas(settings, instituto, fuente):
    settings.GEMINI_API_KEY = "clave-de-prueba"
    contexto, area, carrera = _contexto(instituto, fuente)
    respuesta = gemini._Respuesta(
        titulo="Tu perfil social",
        resumen=RESUMEN,
        fortalezas=["Empatía"],
        areas=[{"area_id": area.pk, "por_que": "Encaja."}],
        carreras=[{"carrera_id": carrera.pk, "motivo": "Real."},
                  {"carrera_id": 999999, "motivo": "Inventada."}],
        proximos_pasos=["Mirá el buscador."],
    )
    with mock.patch.object(gemini, "_cliente"), \
            mock.patch.object(gemini, "_pedir", return_value=respuesta):
        devolucion = ia.generar_devolucion(contexto)
    assert devolucion.es_ia
    assert [c["carrera_id"] for c in devolucion.carreras] == [carrera.pk]


def test_gemini_falla_usa_respaldo(settings, instituto, fuente):
    settings.GEMINI_API_KEY = "clave-de-prueba"
    contexto, _, _ = _contexto(instituto, fuente)
    with mock.patch.object(gemini, "_cliente"), \
            mock.patch.object(gemini, "_pedir", side_effect=TimeoutError):
        devolucion = ia.generar_devolucion(contexto)
    assert not devolucion.es_ia
    assert devolucion.motivo_respaldo == ia.MOTIVO_ERROR


def test_texto_pegado_se_reemplaza(settings, instituto, fuente):
    settings.GEMINI_API_KEY = "clave-de-prueba"
    contexto, area, _ = _contexto(instituto, fuente)
    respuesta = gemini._Respuesta(
        titulo="Tuvocaciónestáenelcuidado",
        resumen=("Te gusta ayudar a otras personas y entender cómo funcionan "
                 "las cosas, y eso encaja muy bien con el área de salud."),
        fortalezas=["Empatía"],
        areas=[{"area_id": area.pk, "por_que": "Encaja."}],
        carreras=[], proximos_pasos=[],
    )
    with mock.patch.object(gemini, "_cliente"), \
            mock.patch.object(gemini, "_pedir", return_value=respuesta):
        devolucion = ia.generar_devolucion(contexto)
    assert devolucion.es_ia
    assert devolucion.titulo == f"Tu perfil {contexto.perfil.codigo}"


RESUMEN = ("Te gusta ayudar a otras personas y entender cómo funcionan las "
           "cosas, y eso encaja muy bien con el área de salud.")


def _catalogo_salud(instituto, fuente, sede):
    area = AreaEstudio.objects.create(nombre="Salud y Bienestar",
                                      codigo_riasec="SI")
    nombres = ["Enfermería", "Radiología", "Instrumentación Quirúrgica"]
    carreras = [Carrera.objects.create(instituto=instituto, nombre=n,
                                       fuente=fuente, area=area)
                for n in nombres]
    # Solo Radiología se dicta de noche.
    OfertaSede.objects.create(carrera=carreras[1], sede=sede,
                              modalidad="presencial", turnos="Noche")
    return area, carreras


def test_eleccion_determinista_y_por_preferencias(instituto, fuente, sede):
    _, carreras = _catalogo_salud(instituto, fuente, sede)
    perfil = riasec.perfil_desde_puntajes(PUNTAJES_SOCIAL)

    def ids(preferencias):
        contexto = ia.Contexto.armar(perfil, preferencias)
        return [c.pk for c in contexto.carreras()]

    sin_preferencia = ids(Preferencias())
    assert sin_preferencia == ids(Preferencias())  # siempre igual
    # Sin preferencias: orden alfabético.
    assert sin_preferencia[:2] == [carreras[0].pk, carreras[2].pk]
    # Con turno noche, primero la que se dicta de noche.
    assert ids(Preferencias(turno="noche"))[0] == carreras[1].pk


def test_el_backend_impone_orden_aunque_la_ia_lo_cambie(
    settings, instituto, fuente, sede
):
    settings.GEMINI_API_KEY = "clave-de-prueba"
    area, _ = _catalogo_salud(instituto, fuente, sede)
    perfil = riasec.perfil_desde_puntajes(PUNTAJES_SOCIAL)
    contexto = ia.Contexto.armar(perfil, Preferencias())
    esperado = contexto.ids_carreras()
    # La IA devuelve las carreras al revés, omite una e inventa otra.
    respuesta = gemini._Respuesta(
        titulo="Tu perfil social", resumen=RESUMEN, fortalezas=["Empatía"],
        areas=[{"area_id": area.pk, "por_que": "Encaja con vos."}],
        carreras=[{"carrera_id": esperado[1], "motivo": "Motivo de la IA."},
                  {"carrera_id": 424242, "motivo": "Inventada."}],
        proximos_pasos=[],
    )
    with mock.patch.object(gemini, "_cliente"), \
            mock.patch.object(gemini, "_pedir", return_value=respuesta):
        devolucion = ia.generar_devolucion(contexto)
    assert devolucion.es_ia
    assert [c["carrera_id"] for c in devolucion.carreras] == esperado
    motivos = {c["carrera_id"]: c["motivo"] for c in devolucion.carreras}
    assert motivos[esperado[1]] == "Motivo de la IA."
    assert "Salud y Bienestar" in motivos[esperado[0]]  # genérico
    # El respaldo recomienda exactamente lo mismo.
    respaldo = ia.generar_devolucion(contexto, usar_ia=False)
    assert [c["carrera_id"] for c in respaldo.carreras] == esperado


def test_temperatura_baja_y_semilla_estable(instituto, fuente, sede):
    _catalogo_salud(instituto, fuente, sede)
    perfil = riasec.perfil_desde_puntajes(PUNTAJES_SOCIAL)
    uno = ia.Contexto.armar(perfil, Preferencias(gusta="cuidar"))
    otro = ia.Contexto.armar(perfil, Preferencias(gusta="cuidar"))
    distinto = ia.Contexto.armar(perfil, Preferencias(gusta="dibujar"))
    assert gemini.TEMPERATURA <= 0.2
    assert gemini._semilla(uno) == gemini._semilla(otro)
    assert gemini._semilla(uno) != gemini._semilla(distinto)
