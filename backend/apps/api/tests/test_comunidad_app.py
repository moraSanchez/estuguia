"""API de la Comunidad para la app (Bloque 7, decisión 04)."""
import pytest

from django.urls import reverse

from apps.comunidad.models import Denuncia, Publicacion, Respuesta, Voto
from apps.cuentas import avatar

pytestmark = pytest.mark.django_db

LISTA = reverse("api:comunidad:publicaciones")
OPCIONES = reverse("api:comunidad:opciones")


def url(nombre, pk):
    return reverse(f"api:comunidad:{nombre}", args=[pk])


@pytest.fixture
def otra(django_user_model):
    return django_user_model.objects.create_user(
        email="sol@example.com", password="clave-segura-123",
        nombre="Sol María Gómez", declara_mayor_18=True,
    )


def consulta(autor, *, estado=Publicacion.Estado.PUBLICADA, **extra):
    datos = {
        "tipo": Publicacion.Tipo.CONSULTA,
        "categoria": Publicacion.Categoria.CURSADA,
        "relacion": "aspirante",
        "titulo": "¿Se puede cursar trabajando?",
        "texto": "Trabajo de mañana y quiero saber si hay turno noche.",
        "estado": estado,
    }
    datos.update(extra)
    return Publicacion.objects.create(autor=autor, **datos)


def nueva(**extra):
    datos = {
        "tipo": "consulta", "categoria": "cursada",
        "titulo": "¿Hay turno noche?",
        "texto": "Quiero saber si se puede cursar de noche.",
        "relacion": "aspirante", "normas": True,
    }
    datos.update(extra)
    return datos


class CompatibilidadTests:
    def test_la_consulta_de_la_app_ignora_el_instituto(self, api, otra,
                                                       instituto):
        api.force_authenticate(otra)
        respuesta = api.post(
            LISTA, nueva(instituto_id=instituto.pk), format="json"
        )
        assert respuesta.status_code == 201
        assert respuesta.json()["publicacion"]["instituto"] is None


class FotoAutorTests:
    def test_expone_la_foto_o_null(self, api, otra, estudiante):
        publicacion = consulta(otra)
        Respuesta.objects.create(
            publicacion=publicacion, autor=estudiante, relacion="aspirante",
            texto="Gracias!", estado=Respuesta.Estado.PUBLICADA,
        )
        datos = api.get(LISTA).json()["results"][0]
        assert datos["autor_foto"] is None
        assert datos["respuestas"][0]["autor_foto"] is None

        avatar.guardar_bytes(otra, b"foto")
        avatar.guardar_bytes(estudiante, b"foto-2")
        datos = api.get(LISTA).json()["results"][0]
        ruta = url("foto_autor", otra.pk)
        assert datos["autor_foto"] == f"http://testserver{ruta}?v=1"
        assert api.get(datos["autor_foto"]).content == b"foto"
        respuesta = api.get(datos["respuestas"][0]["autor_foto"])
        assert respuesta.content == b"foto-2"
        assert respuesta["Content-Type"] == "image/webp"

    def test_solo_de_quien_tiene_algo_publicado(self, api, api_logueada,
                                                otra, estudiante):
        avatar.guardar_bytes(otra, b"foto")
        avatar.guardar_bytes(estudiante, b"propia")
        consulta(otra, estado=Publicacion.Estado.PENDIENTE)
        oculta = consulta(estudiante, estado=Publicacion.Estado.OCULTA)
        Respuesta.objects.create(
            publicacion=oculta, autor=otra, relacion="aspirante",
            texto="Hola", estado=Respuesta.Estado.PUBLICADA,
        )
        assert api_logueada.get(url("foto_autor", otra.pk)
                                ).status_code == 404
        propia = api_logueada.get(url("foto_autor", estudiante.pk))
        assert propia.content == b"propia"


class ListaTests:
    def test_sin_sesion_ve_solo_publicadas(self, api, otra):
        visible = consulta(otra)
        consulta(otra, estado=Publicacion.Estado.PENDIENTE)
        consulta(otra, estado=Publicacion.Estado.OCULTA)
        datos = api.get(LISTA).json()
        assert datos["count"] == 1
        publicacion = datos["results"][0]
        assert publicacion["id"] == visible.pk
        assert publicacion["autor"] == "Sol M."
        assert "sol@example.com" not in str(datos)
        assert publicacion["votada"] is False
        assert publicacion["es_propia"] is False

    def test_autor_ve_las_suyas_en_moderacion(self, api_logueada,
                                              estudiante, otra):
        propia = consulta(estudiante, estado=Publicacion.Estado.PENDIENTE)
        consulta(otra, estado=Publicacion.Estado.PENDIENTE)
        datos = api_logueada.get(LISTA).json()
        assert [p["id"] for p in datos["results"]] == [propia.pk]
        assert datos["results"][0]["estado"] == "pendiente"
        assert datos["results"][0]["es_propia"] is True

    def test_respuestas_visibles(self, api_logueada, estudiante, otra):
        publicacion = consulta(otra)
        Respuesta.objects.create(publicacion=publicacion, autor=otra,
                                 relacion="egresado", texto="Sí, hay.",
                                 estado=Respuesta.Estado.PUBLICADA)
        Respuesta.objects.create(publicacion=publicacion, autor=estudiante,
                                 relacion="aspirante", texto="Gracias!",
                                 estado=Respuesta.Estado.PENDIENTE)
        Respuesta.objects.create(publicacion=publicacion, autor=otra,
                                 relacion="aspirante", texto="Pendiente",
                                 estado=Respuesta.Estado.PENDIENTE)
        respuestas = api_logueada.get(LISTA).json()["results"][0][
            "respuestas"]
        assert [r["texto"] for r in respuestas] == ["Sí, hay.", "Gracias!"]
        assert respuestas[0]["relacion_nombre"] == "Egresado/a"
        assert respuestas[1]["estado"] == "pendiente"

    def test_filtros_texto_y_orden(self, api, otra, estudiante, instituto):
        vieja = consulta(otra, titulo="Enfermería de noche")
        resena = Publicacion.objects.create(
            autor=otra, tipo=Publicacion.Tipo.RESENA, relacion="egresado",
            titulo="Muy buena", texto="Me encantó la cursada del lugar.",
            instituto=instituto, puntaje=5,
            estado=Publicacion.Estado.PUBLICADA,
        )
        Voto.objects.create(publicacion=vieja, usuario=estudiante)

        def ids(**filtros):
            return [p["id"] for p in api.get(LISTA, filtros).json()[
                "results"]]

        assert ids() == [resena.pk, vieja.pk]
        assert ids(orden="votadas") == [vieja.pk, resena.pk]
        assert ids(categoria="resenas") == [resena.pk]
        assert ids(categoria="cursada") == [vieja.pk]
        assert ids(q="enfermería") == [vieja.pk]
        assert ids(q="Prueba") == [resena.pk]  # nombre del instituto
        datos = api.get(LISTA, {"categoria": "resenas"}).json()["results"][0]
        assert datos["instituto"] == {"id": instituto.pk,
                                      "nombre": instituto.nombre}
        assert datos["puntaje"] == 5

    def test_diez_por_pagina(self, api, otra):
        for numero in range(12):
            consulta(otra, titulo=f"Consulta {numero}")
        primera = api.get(LISTA).json()
        assert primera["count"] == 12 and len(primera["results"]) == 10
        assert len(api.get(LISTA, {"page": 2}).json()["results"]) == 2


def test_opciones(api, instituto):
    datos = api.get(OPCIONES).json()
    assert datos["categorias"][0] == {"valor": "", "etiqueta": "Todas"}
    assert {"valor": "resenas", "etiqueta": "Reseñas"} in datos["categorias"]
    assert len(datos["categorias_consulta"]) == 4
    assert datos["ordenes"][1] == {"valor": "votadas",
                                   "etiqueta": "Más votadas"}
    assert datos["relaciones"][2] == {"valor": "egresado",
                                      "etiqueta": "Egresado/a"}
    assert datos["institutos"] == [{"id": instituto.pk,
                                    "nombre": instituto.nombre}]
    assert "Trabajar y estudiar" in datos["temas_populares"]
    assert datos["minimo_caracteres"] == 20


class PublicarTests:
    def test_pide_sesion(self, api):
        assert api.post(LISTA, nueva(), format="json").status_code == 401

    def test_consulta_queda_en_moderacion(self, api_logueada, estudiante):
        respuesta = api_logueada.post(LISTA, nueva(), format="json")
        assert respuesta.status_code == 201
        datos = respuesta.json()
        assert datos["mensaje"].startswith("Publicación enviada.")
        assert datos["publicacion"]["estado"] == "pendiente"
        assert Publicacion.objects.get().autor == estudiante

    def test_resena(self, api_logueada, instituto):
        datos = nueva(tipo="resena", categoria="cursada",
                      instituto_id=instituto.pk, puntaje=4)
        respuesta = api_logueada.post(LISTA, datos, format="json")
        assert respuesta.status_code == 201
        publicacion = Publicacion.objects.get()
        assert publicacion.categoria == "" and publicacion.puntaje == 4
        repetida = api_logueada.post(LISTA, datos, format="json")
        assert repetida.json() == {
            "instituto": ["Ya publicaste una reseña de este instituto."]
        }

    @pytest.mark.parametrize("datos, campo", [
        ({"titulo": " "}, "titulo"),
        ({"texto": "corto"}, "texto"),
        ({"categoria": ""}, "categoria"),
        ({"relacion": ""}, "relacion"),
        ({"normas": False}, "normas"),
        ({"tipo": "resena", "instituto_id": 9999, "puntaje": 4},
         "instituto"),
        ({"tipo": "resena", "puntaje": None}, "puntaje"),
    ])
    def test_validaciones(self, api_logueada, datos, campo):
        respuesta = api_logueada.post(LISTA, nueva(**datos), format="json")
        assert respuesta.status_code == 400
        assert campo in respuesta.json()
        assert not Publicacion.objects.exists()


class ParticiparTests:
    def test_votar_y_quitar(self, api_logueada, otra):
        publicacion = consulta(otra)
        votar = api_logueada.post(url("voto", publicacion.pk))
        assert votar.json() == {"votada": True, "cantidad_votos": 1}
        assert api_logueada.get(LISTA).json()["results"][0]["votada"]
        quitar = api_logueada.post(url("voto", publicacion.pk))
        assert quitar.json() == {"votada": False, "cantidad_votos": 0}

    def test_responder(self, api_logueada, otra):
        publicacion = consulta(otra)
        respuesta = api_logueada.post(
            url("respuestas", publicacion.pk),
            {"texto": "Yo curso de noche y se puede.",
             "relacion": "estudiante"},
            format="json",
        )
        assert respuesta.status_code == 201
        datos = respuesta.json()
        assert datos["mensaje"] == "Respuesta publicada. Ya la ven todos."
        assert datos["publicacion"]["respuestas"][0]["estado"] == (
            "publicada")

    def test_respuesta_corta(self, api_logueada, otra):
        publicacion = consulta(otra)
        respuesta = api_logueada.post(
            url("respuestas", publicacion.pk),
            {"texto": "ok", "relacion": "estudiante"}, format="json",
        )
        assert respuesta.json() == {"texto": ["Escribí una respuesta."]}

    def test_denunciar_y_ocultar(self, api, otra, django_user_model):
        publicacion = consulta(otra)
        for numero in range(3):
            usuario = django_user_model.objects.create_user(
                email=f"d{numero}@example.com", password="x" * 12,
                nombre="Denunciante", declara_mayor_18=True,
            )
            api.force_authenticate(user=usuario)
            datos = api.post(url("denuncia", publicacion.pk)).json()
            assert datos["nueva"] is True
            assert datos["mensaje"].startswith("Gracias.")
            if numero == 0:
                repetida = api.post(url("denuncia", publicacion.pk)).json()
                assert repetida == {
                    "nueva": False,
                    "mensaje": "Ya habías denunciado esta publicación.",
                }
        # Oculta: ya no se puede interactuar (como la web).
        assert api.post(url("denuncia", publicacion.pk)).status_code == 404
        publicacion.refresh_from_db()
        assert publicacion.estado == Publicacion.Estado.OCULTA
        assert Denuncia.objects.count() == 3

    @pytest.mark.parametrize("nombre", ["voto", "respuestas", "denuncia"])
    def test_no_publicada_da_404(self, api_logueada, estudiante, nombre):
        pendiente = consulta(estudiante, estado=Publicacion.Estado.PENDIENTE)
        assert api_logueada.post(url(nombre, pendiente.pk), {},
                                 format="json").status_code == 404

    @pytest.mark.parametrize("nombre", ["voto", "respuestas", "denuncia"])
    def test_pide_sesion(self, api, otra, nombre):
        publicacion = consulta(otra)
        assert api.post(url(nombre, publicacion.pk)).status_code == 401
