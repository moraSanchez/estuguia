"""API de la Comunidad a la par del sitio: adjuntos, guardadas, editar y
eliminar lo propio, y denunciar respuestas."""
from io import BytesIO

import pytest
from PIL import Image
from rest_framework.test import APIClient

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.comunidad.models import (
    AdjuntoPublicacion,
    DenunciaRespuesta,
    Publicacion,
    PublicacionGuardada,
    Respuesta,
)

pytestmark = pytest.mark.django_db

LISTA = reverse("api:comunidad:publicaciones")
SPAM = "Publicidad / Spam"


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
        "relacion": "aspirante", "titulo": "¿Turno noche?",
        "texto": "Quiero saber si hay turno noche.", "estado": estado,
    }
    datos.update(extra)
    return Publicacion.objects.create(autor=autor, **datos)


def respuesta_de(autor, publicacion, **extra):
    return Respuesta.objects.create(**{
        "publicacion": publicacion, "autor": autor, "relacion": "estudiante",
        "texto": "Sí, hay turno noche.", **extra,
    })


def imagen(nombre="foto.png"):
    salida = BytesIO()
    Image.new("RGB", (40, 30), "red").save(salida, format="PNG")
    return SimpleUploadedFile(nombre, salida.getvalue(), "image/png")


def pdf(nombre="resumen.pdf"):
    return SimpleUploadedFile(nombre, b"%PDF-1.4\n%prueba\n",
                              "application/pdf")


def formulario(**extra):
    datos = {
        "tipo": "consulta", "categoria": "cursada",
        "titulo": "¿Hay turno noche?", "texto": "Quiero saber.",
        "relacion": "aspirante", "normas": "true",
    }
    datos.update(extra)
    return datos


# ---------------------------------------------------------------------
# Adjuntos
# ---------------------------------------------------------------------
class AdjuntosTests:
    def test_imagen_en_multipart(self, api_logueada):
        respuesta = api_logueada.post(
            LISTA, formulario(adjunto=imagen()), format="multipart"
        )
        assert respuesta.status_code == 201
        adjunto = respuesta.json()["publicacion"]["adjunto"]
        guardado = AdjuntoPublicacion.objects.get()
        assert adjunto["id"] == guardado.pk
        assert adjunto["nombre"] == "foto.webp"
        assert adjunto["tipo_contenido"] == "image/webp"
        assert adjunto["es_imagen"] is True
        assert adjunto["url"].endswith(url("adjunto", guardado.pk))
        # Publicada: el archivo lo ve cualquiera.
        archivo = APIClient().get(url("adjunto", guardado.pk))
        assert archivo.status_code == 200
        assert archivo["Content-Type"] == "image/webp"
        assert archivo["X-Content-Type-Options"] == "nosniff"

    def test_pdf(self, api_logueada):
        respuesta = api_logueada.post(
            LISTA, formulario(adjunto=pdf()), format="multipart"
        )
        adjunto = respuesta.json()["publicacion"]["adjunto"]
        assert (adjunto["nombre"], adjunto["es_imagen"]) == (
            "resumen.pdf", False
        )
        archivo = APIClient().get(url("adjunto", adjunto["id"]))
        assert archivo.content.startswith(b"%PDF-")

    @pytest.mark.parametrize("archivo, mensaje", [
        (SimpleUploadedFile("nota.txt", b"hola", "text/plain"),
         "Formato no admitido."),
        (SimpleUploadedFile("falso.pdf", b"no es pdf", "application/pdf"),
         "El archivo no es un PDF válido."),
        (SimpleUploadedFile("falsa.png", b"no es imagen", "image/png"),
         "El archivo no es una imagen válida."),
    ])
    def test_archivo_no_valido(self, api_logueada, archivo, mensaje):
        respuesta = api_logueada.post(
            LISTA, formulario(adjunto=archivo), format="multipart"
        )
        assert respuesta.status_code == 400
        assert respuesta.json()["adjunto"][0].startswith(mensaje)
        assert not Publicacion.objects.exists()

    def test_adjunto_de_algo_no_visible(self, api, otra):
        oculta = consulta(otra, estado=Publicacion.Estado.OCULTA)
        adjunto = AdjuntoPublicacion.objects.create(
            publicacion=oculta, nombre="a.pdf",
            tipo_contenido="application/pdf", contenido=b"%PDF-1",
        )
        assert api.get(url("adjunto", adjunto.pk)).status_code == 404


# ---------------------------------------------------------------------
# Editar y eliminar la publicación propia
# ---------------------------------------------------------------------
class PublicacionPropiaTests:
    def test_editar_solo_lo_enviado(self, api_logueada, estudiante):
        publicacion = consulta(estudiante)
        respuesta = api_logueada.patch(
            url("publicacion", publicacion.pk),
            {"titulo": "¿Hay turno noche en 2027?"}, format="json",
        )
        assert respuesta.status_code == 200
        datos = respuesta.json()
        assert datos["mensaje"] == "Cambios guardados."
        assert datos["publicacion"]["titulo"] == "¿Hay turno noche en 2027?"
        assert datos["publicacion"]["texto"] == publicacion.texto
        assert datos["publicacion"]["categoria"] == "cursada"

    def test_sin_cambios(self, api_logueada, estudiante):
        publicacion = consulta(estudiante)
        respuesta = api_logueada.patch(
            url("publicacion", publicacion.pk), {}, format="json"
        )
        assert respuesta.json()["mensaje"] == "No hubo cambios."

    def test_cambiar_y_quitar_el_adjunto(self, api_logueada, estudiante):
        publicacion = consulta(estudiante)
        cambio = api_logueada.patch(
            url("publicacion", publicacion.pk), {"adjunto": pdf()},
            format="multipart",
        )
        assert cambio.json()["publicacion"]["adjunto"]["nombre"] == (
            "resumen.pdf"
        )
        quitar = api_logueada.patch(
            url("publicacion", publicacion.pk), {"quitar_adjunto": True},
            format="json",
        )
        assert quitar.json()["publicacion"]["adjunto"] is None
        assert not AdjuntoPublicacion.objects.exists()

    @pytest.mark.parametrize("datos, campo", [
        ({"titulo": " "}, "titulo"),
        ({"texto": ""}, "texto"),
        ({"categoria": "otra"}, "categoria"),
    ])
    def test_validaciones(self, api_logueada, estudiante, datos, campo):
        publicacion = consulta(estudiante)
        respuesta = api_logueada.patch(
            url("publicacion", publicacion.pk), datos, format="json"
        )
        assert respuesta.status_code == 400
        assert campo in respuesta.json()

    def test_eliminar(self, api_logueada, estudiante, otra):
        publicacion = consulta(estudiante)
        respuesta_de(otra, publicacion)
        respuesta = api_logueada.delete(url("publicacion", publicacion.pk))
        assert respuesta.status_code == 204
        assert not Publicacion.objects.exists()
        assert not Respuesta.objects.exists()

    @pytest.mark.parametrize("metodo", ["patch", "delete"])
    def test_ajena_da_404(self, api_logueada, otra, metodo):
        ajena = consulta(otra)
        respuesta = getattr(api_logueada, metodo)(
            url("publicacion", ajena.pk), {"titulo": "X"}, format="json"
        )
        assert respuesta.status_code == 404
        ajena.refresh_from_db()
        assert ajena.titulo == "¿Turno noche?"

    def test_oculta_por_denuncias_da_404(self, api_logueada, estudiante):
        oculta = consulta(estudiante, estado=Publicacion.Estado.OCULTA)
        assert api_logueada.delete(
            url("publicacion", oculta.pk)
        ).status_code == 404

    @pytest.mark.parametrize("metodo", ["patch", "delete"])
    def test_pide_sesion(self, api, otra, metodo):
        publicacion = consulta(otra)
        assert getattr(api, metodo)(
            url("publicacion", publicacion.pk)
        ).status_code == 401


# ---------------------------------------------------------------------
# Guardadas
# ---------------------------------------------------------------------
class GuardadasTests:
    def test_guardar_quitar_y_filtrar(self, api_logueada, estudiante, otra):
        guardada, otra_publicacion = consulta(otra), consulta(otra)
        assert api_logueada.post(url("guardada", guardada.pk)).json() == {
            "guardada": True
        }
        lista = api_logueada.get(LISTA, {"categoria": "guardadas"}).json()
        assert [p["id"] for p in lista["results"]] == [guardada.pk]
        assert lista["results"][0]["guardada"] is True
        todas = api_logueada.get(LISTA).json()["results"]
        assert {p["id"]: p["guardada"] for p in todas} == {
            guardada.pk: True, otra_publicacion.pk: False,
        }
        assert api_logueada.post(url("guardada", guardada.pk)).json() == {
            "guardada": False
        }
        assert not PublicacionGuardada.objects.exists()

    def test_guardadas_pide_sesion(self, api):
        respuesta = api.get(LISTA, {"categoria": "guardadas"})
        assert respuesta.status_code == 401

    def test_no_visible_da_404(self, api_logueada, otra):
        oculta = consulta(otra, estado=Publicacion.Estado.OCULTA)
        assert api_logueada.post(
            url("guardada", oculta.pk)
        ).status_code == 404

    def test_propia_en_moderacion_se_puede_guardar(self, api_logueada,
                                                   estudiante):
        pendiente = consulta(estudiante, estado=Publicacion.Estado.PENDIENTE)
        assert api_logueada.post(
            url("guardada", pendiente.pk)
        ).json()["guardada"] is True


# ---------------------------------------------------------------------
# Denuncias de publicaciones
# ---------------------------------------------------------------------
class DenunciaPublicacionTests:
    def test_motivo_y_detalle(self, api_logueada, otra):
        publicacion = consulta(otra)
        api_logueada.post(
            url("denuncia", publicacion.pk),
            {"motivo": SPAM, "detalle": "Vende cursos"}, format="json",
        )
        assert publicacion.denuncias.get().motivo == f"{SPAM}: Vende cursos"
        dato, = api_logueada.get(LISTA).json()["results"]
        assert dato["ya_denunciada"] is True

    def test_sin_motivo_sigue_andando(self, api_logueada, otra):
        """Las versiones viejas de la app no mandan el motivo."""
        publicacion = consulta(otra)
        datos = api_logueada.post(url("denuncia", publicacion.pk)).json()
        assert datos["nueva"] is True
        assert publicacion.denuncias.get().motivo == ""


# ---------------------------------------------------------------------
# Respuestas: propias y denuncias
# ---------------------------------------------------------------------
class RespuestasTests:
    def test_es_propia_y_ya_denunciada(self, api_logueada, estudiante,
                                       otra):
        publicacion = consulta(otra)
        propia = respuesta_de(estudiante, publicacion)
        ajena = respuesta_de(otra, publicacion)
        DenunciaRespuesta.objects.create(respuesta=ajena, usuario=estudiante)
        respuestas = api_logueada.get(LISTA).json()["results"][0][
            "respuestas"]
        assert {r["id"]: (r["es_propia"], r["ya_denunciada"])
                for r in respuestas} == {
            propia.pk: (True, False), ajena.pk: (False, True),
        }
        sin_sesion = APIClient().get(LISTA).json()["results"][0][
            "respuestas"]
        assert not any(r["es_propia"] or r["ya_denunciada"]
                       for r in sin_sesion)

    def test_editar(self, api_logueada, estudiante, otra):
        publicacion = consulta(otra)
        propia = respuesta_de(estudiante, publicacion)
        respuesta = api_logueada.patch(
            url("respuesta", propia.pk),
            {"texto": "Sí, de 18 a 22 h."}, format="json",
        )
        assert respuesta.status_code == 200
        datos = respuesta.json()
        assert datos["mensaje"] == "Respuesta actualizada."
        assert datos["publicacion"]["id"] == publicacion.pk
        assert datos["publicacion"]["respuestas"][0]["texto"] == (
            "Sí, de 18 a 22 h."
        )
        propia.refresh_from_db()
        assert propia.estado == Respuesta.Estado.PUBLICADA

    def test_editar_texto_corto(self, api_logueada, estudiante, otra):
        propia = respuesta_de(estudiante, consulta(otra))
        respuesta = api_logueada.patch(
            url("respuesta", propia.pk), {"texto": "ok"}, format="json"
        )
        assert respuesta.json() == {"texto": ["Escribí una respuesta."]}

    def test_eliminar(self, api_logueada, estudiante, otra):
        propia = respuesta_de(estudiante, consulta(otra))
        assert api_logueada.delete(
            url("respuesta", propia.pk)
        ).status_code == 204
        assert not Respuesta.objects.exists()

    @pytest.mark.parametrize("metodo", ["patch", "delete"])
    def test_ajena_da_404(self, api_logueada, otra, metodo):
        ajena = respuesta_de(otra, consulta(otra))
        respuesta = getattr(api_logueada, metodo)(
            url("respuesta", ajena.pk), {"texto": "Cambiada."},
            format="json",
        )
        assert respuesta.status_code == 404
        assert Respuesta.objects.get().texto == "Sí, hay turno noche."

    def test_denunciar(self, api_logueada, estudiante, otra):
        ajena = respuesta_de(otra, consulta(otra))
        datos = api_logueada.post(
            url("denuncia_respuesta", ajena.pk), {"motivo": SPAM},
            format="json",
        ).json()
        assert datos == {
            "nueva": True,
            "mensaje": "Gracias. El equipo revisa las denuncias en un plazo "
                       "máximo de 72 h.",
        }
        assert ajena.denuncias.get().motivo == SPAM
        repetida = api_logueada.post(
            url("denuncia_respuesta", ajena.pk), {"motivo": SPAM},
            format="json",
        ).json()
        assert repetida == {
            "nueva": False,
            "mensaje": "Ya habías denunciado esta respuesta.",
        }

    @pytest.mark.parametrize("cuerpo", [{}, {"motivo": "Me cae mal"}])
    def test_denunciar_pide_un_motivo_de_la_lista(self, api_logueada, otra,
                                                  cuerpo):
        ajena = respuesta_de(otra, consulta(otra))
        respuesta = api_logueada.post(
            url("denuncia_respuesta", ajena.pk), cuerpo, format="json"
        )
        assert respuesta.status_code == 400
        assert respuesta.json() == {
            "motivo": ["Elegí un motivo para denunciar."]
        }
        assert not DenunciaRespuesta.objects.exists()

    def test_la_propia_no_se_denuncia(self, api_logueada, estudiante, otra):
        propia = respuesta_de(estudiante, consulta(otra))
        assert api_logueada.post(
            url("denuncia_respuesta", propia.pk), {"motivo": SPAM},
            format="json",
        ).status_code == 404

    def test_tres_denuncias_la_ocultan(self, api, otra, django_user_model):
        ajena = respuesta_de(otra, consulta(otra))
        for numero in range(3):
            api.force_authenticate(django_user_model.objects.create_user(
                email=f"d{numero}@example.com", password="x" * 12,
                nombre="Denunciante",
            ))
            api.post(url("denuncia_respuesta", ajena.pk),
                     {"motivo": SPAM}, format="json")
        ajena.refresh_from_db()
        assert ajena.estado == Respuesta.Estado.PENDIENTE
        # Ya no está a la vista: no se puede volver a denunciar.
        assert api.post(url("denuncia_respuesta", ajena.pk),
                        {"motivo": SPAM},
                        format="json").status_code == 404

    @pytest.mark.parametrize("metodo, nombre", [
        ("patch", "respuesta"), ("delete", "respuesta"),
        ("post", "denuncia_respuesta"),
    ])
    def test_pide_sesion(self, api, otra, metodo, nombre):
        ajena = respuesta_de(otra, consulta(otra))
        assert getattr(api, metodo)(
            url(nombre, ajena.pk)
        ).status_code == 401
