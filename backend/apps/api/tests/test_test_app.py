"""API del test vocacional para la app (Bloque 5)."""
import uuid
from unittest import mock

import pytest

from django.core import signing
from django.core.management import call_command
from django.urls import reverse

from apps.catalogo.models import Carrera
from apps.vocacional import riasec
from apps.vocacional.ia.devolucion import IA, Devolucion
from apps.vocacional.models import ConsultaIA, TestResultado

pytestmark = pytest.mark.django_db

DISPOSITIVO = str(uuid.uuid4())
GENERAR = "apps.vocacional.ia.generar_devolucion"


def url(nombre, *args):
    return reverse(f"api:test:{nombre}", args=args)


@pytest.fixture(autouse=True)
def banco():
    call_command("cargar_preguntas_test")


@pytest.fixture
def publicada(carrera):
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.save()
    return carrera


def envio(valor=3, **extra):
    datos = {"version": 1, "respuestas": [valor] * 24,
             "gusta": "Me gusta ayudar", "turno": "noche"}
    datos.update(extra)
    return datos


def devolucion_ia(contexto, **_):
    return Devolucion(
        titulo="Hola", resumen="Resumen de la IA.", fortalezas=["Empatía"],
        areas=[{"area_id": a.area.pk, "nombre": a.area.nombre,
                "por_que": "Encaja."} for a in contexto.afines],
        carreras=[{"carrera_id": c.pk, "area_id": a.area.pk,
                   "motivo": "Motivo IA."} for c, a in contexto.elegidas],
        proximos_pasos=["Mirá la ficha"], fuente=IA, modelo="falso",
    )


def responder(api, datos=None, dispositivo=DISPOSITIVO):
    encabezados = {"HTTP_X_DISPOSITIVO": dispositivo} if dispositivo else {}
    return api.post(url("responder"), datos or envio(), format="json",
                    **encabezados)


class CuestionarioTests:
    def test_bloques_escala_y_cupo(self, api, settings):
        settings.IA_LIMITE_TESTS_DIARIOS = 3
        datos = api.get(url("cuestionario")).json()
        assert datos["version"] == 1
        assert datos["total"] == 24
        assert [len(b) for b in datos["bloques"]] == [4] * 6
        assert datos["bloques"][1][0]["indice"] == 4
        assert [e["etiqueta"] for e in datos["escala"]] == [
            "Nada", "Poco", "Algo", "Bastante", "Mucho"]
        assert datos["turnos"][0] == {"valor": "",
                                      "etiqueta": "Sin preferencia"}
        assert datos["ia_restantes"] == 3 and datos["limite_ia"] == 3
        assert datos["whatsapp_orientacion"].startswith("https://wa.me/")

    def test_cupo_por_dispositivo(self, api, settings):
        settings.IA_LIMITE_TESTS_DIARIOS = 3
        ConsultaIA.objects.create(sesion=f"app-{DISPOSITIVO}", exitosa=True)
        datos = api.get(url("cuestionario"),
                        HTTP_X_DISPOSITIVO=DISPOSITIVO).json()
        assert datos["ia_restantes"] == 2


class ResponderTests:
    def test_logueada_guarda_en_el_historial(self, api_logueada, area,
                                             publicada, settings):
        settings.GEMINI_API_KEY = ""
        respuesta = responder(api_logueada, dispositivo=None)
        assert respuesta.status_code == 201
        datos = respuesta.json()
        resultado = TestResultado.objects.get()
        assert datos["id"] == resultado.pk and datos["guardado"]
        assert datos["ficha"] is None
        assert datos["puede_regenerar"]  # respaldo, sin IA
        assert resultado.respuestas.count() == 24

    def test_puntaje_con_reglas_fijas(self, api, area, settings):
        settings.GEMINI_API_KEY = ""
        valores = [1, 2, 3, 4, 5, 3] * 4
        datos = responder(api, envio(respuestas=valores)).json()
        from apps.vocacional import selectors
        _, preguntas = selectors.cuestionario()
        esperado = riasec.calcular_perfil([p["dim"] for p in preguntas],
                                          valores)
        assert datos["resultado"]["puntajes"] == esperado.puntajes
        assert datos["resultado"]["codigo"] == esperado.codigo
        dimensiones = datos["resultado"]["dimensiones"]
        assert [d["letra"] for d in dimensiones] == esperado.ranking

    def test_invitada_no_guarda_y_recibe_ficha(
        self, api, area, publicada, settings
    ):
        settings.GEMINI_API_KEY = ""
        datos = responder(api).json()
        assert TestResultado.objects.count() == 0
        assert datos["id"] is None and not datos["guardado"]
        assert datos["ficha"]
        assert datos["resultado"]["turno"] == "noche"
        assert datos["whatsapp_orientacion"].startswith("https://wa.me/")

    def test_invitada_sin_dispositivo(self, api):
        respuesta = responder(api, dispositivo=None)
        assert respuesta.status_code == 400
        assert respuesta.json()["code"] == "sin_dispositivo"

    def test_version_vieja(self, api):
        respuesta = responder(api, envio(version=0))
        assert respuesta.status_code == 400
        assert respuesta.json() == {
            "detail": "El cuestionario se actualizó mientras lo respondías. "
                      "Volvé a empezar, por favor.",
            "code": "cuestionario_actualizado",
        }

    @pytest.mark.parametrize("respuestas", [[3] * 23, [3] * 23 + [6],
                                            [0] + [3] * 23])
    def test_faltan_respuestas(self, api, respuestas):
        respuesta = responder(api, envio(respuestas=respuestas))
        assert respuesta.status_code == 400
        assert respuesta.json()["detail"] == (
            "Faltan respuestas: completá todo el test.")

    def test_con_ia_descuenta_el_cupo(self, api, area, publicada, settings):
        settings.GEMINI_API_KEY = "x"
        settings.IA_LIMITE_TESTS_DIARIOS = 3
        with mock.patch(GENERAR, side_effect=devolucion_ia):
            datos = responder(api).json()
        assert datos["resultado"]["es_ia"]
        assert not datos["puede_regenerar"]
        assert datos["ia_restantes"] == 2
        carrera = datos["resultado"]["carreras"][0]
        assert carrera["carrera"]["id"] == publicada.pk
        assert carrera["publicada"] and carrera["motivo"] == "Motivo IA."
        assert datos["resultado"]["areas"][0]["afinidad"] >= 0

    def test_sin_cupo_usa_el_respaldo(self, api, area, settings):
        settings.GEMINI_API_KEY = "x"
        settings.IA_LIMITE_TESTS_DIARIOS = 1
        ConsultaIA.objects.create(sesion=f"app-{DISPOSITIVO}", exitosa=True)
        with mock.patch(GENERAR, wraps=devolucion_ia) as generar:
            datos = responder(api).json()
        assert generar.call_args.kwargs["usar_ia"] is False
        assert datos["ia_restantes"] == 0


class RegenerarTests:
    def test_invitada_regenera_con_la_ficha(
        self, api, area, publicada, settings
    ):
        settings.GEMINI_API_KEY = ""
        ficha = responder(api).json()["ficha"]
        settings.GEMINI_API_KEY = "x"
        with mock.patch(GENERAR, side_effect=devolucion_ia):
            datos = api.post(url("regenerar_invitada"), {"ficha": ficha},
                             format="json",
                             HTTP_X_DISPOSITIVO=DISPOSITIVO).json()
        assert datos["regenerado"] and datos["tipo"] == "exito"
        assert datos["mensaje"] == "Listo: actualizamos tu análisis con IA."
        assert datos["test"]["resultado"]["es_ia"]
        assert datos["test"]["ficha"] != ficha

    def test_ficha_alterada(self, api):
        ficha = signing.dumps({"puntajes": {}}, salt="otra")
        respuesta = api.post(url("regenerar_invitada"), {"ficha": ficha},
                             format="json", HTTP_X_DISPOSITIVO=DISPOSITIVO)
        assert respuesta.status_code == 400
        assert respuesta.json()["code"] == "ficha_invalida"

    def test_guardado_mismas_carreras(self, api_logueada, area, publicada,
                                      settings):
        settings.GEMINI_API_KEY = ""
        antes = responder(api_logueada).json()
        settings.GEMINI_API_KEY = "x"
        with mock.patch(GENERAR, side_effect=devolucion_ia):
            datos = api_logueada.post(url("regenerar", antes["id"])).json()
        assert datos["regenerado"]
        despues = datos["test"]["resultado"]
        assert despues["es_ia"] and despues["puntajes"] == (
            antes["resultado"]["puntajes"])
        assert ([c["carrera"]["id"] for c in despues["carreras"]]
                == [c["carrera"]["id"]
                    for c in antes["resultado"]["carreras"]])
        assert Devolucion.desde_json(
            TestResultado.objects.get().devolucion_ia).es_ia

    def test_sin_cupo(self, api_logueada, estudiante, area, settings):
        settings.GEMINI_API_KEY = ""
        pk = responder(api_logueada).json()["id"]
        settings.GEMINI_API_KEY = "x"
        settings.IA_LIMITE_TESTS_DIARIOS = 1
        ConsultaIA.objects.create(usuario=estudiante, exitosa=True)
        with mock.patch(GENERAR) as generar:
            datos = api_logueada.post(url("regenerar", pk)).json()
        generar.assert_not_called()
        assert not datos["regenerado"] and datos["tipo"] == "info"
        assert datos["mensaje"].startswith("Por hoy ya usaste")

    def test_ia_caida(self, api_logueada, area, settings):
        settings.GEMINI_API_KEY = ""
        pk = responder(api_logueada).json()["id"]
        settings.GEMINI_API_KEY = "x"
        with mock.patch(GENERAR, return_value=Devolucion(
                titulo="t", resumen="r", motivo_respaldo="error")):
            datos = api_logueada.post(url("regenerar", pk)).json()
        assert not datos["regenerado"]
        assert datos["mensaje"].startswith("La IA no está respondiendo")

    def test_ya_tiene_ia(self, api_logueada, area, settings):
        settings.GEMINI_API_KEY = "x"
        with mock.patch(GENERAR, side_effect=devolucion_ia):
            pk = responder(api_logueada).json()["id"]
        with mock.patch(GENERAR) as generar:
            datos = api_logueada.post(url("regenerar", pk)).json()
        generar.assert_not_called()
        assert not datos["regenerado"] and datos["mensaje"] == ""


class HistorialTests:
    def test_pide_sesion(self, api):
        assert api.get(url("historial")).status_code == 401

    def test_lista_ve_y_borra_los_propios(self, api_logueada, area,
                                          settings, django_user_model):
        settings.GEMINI_API_KEY = ""
        pk = responder(api_logueada).json()["id"]
        historial = api_logueada.get(url("historial")).json()
        assert [r["id"] for r in historial] == [pk]
        assert historial[0]["con_ia"] is False
        assert historial[0]["codigo"]
        assert api_logueada.get(url("resultado", pk)).json()["guardado"]

        otra = django_user_model.objects.create_user(
            email="otra@example.com", password="clave-segura-123",
            nombre="Sol", declara_mayor_18=True,
        )
        api_logueada.force_authenticate(user=otra)
        assert api_logueada.get(url("resultado", pk)).status_code == 404
        assert api_logueada.delete(url("resultado", pk)).status_code == 404
        assert TestResultado.objects.count() == 1

    def test_borrar(self, api_logueada, area, settings):
        settings.GEMINI_API_KEY = ""
        pk = responder(api_logueada).json()["id"]
        assert api_logueada.delete(url("resultado", pk)).status_code == 204
        assert TestResultado.objects.count() == 0
        assert api_logueada.get(url("resultado", pk)).status_code == 404
