"""Pruebas de las pestañas Comunidad y Panel admin del sitio."""
import pytest

from django.urls import reverse

from apps.catalogo.models import Carrera
from apps.comunidad.models import Publicacion
from apps.trazabilidad.models import Auditoria

pytestmark = pytest.mark.django_db

TEXTO = "Quiero saber si se puede cursar trabajando de día."


def _datos_consulta(**extra):
    return {"tipo": "consulta", "categoria": "cursada",
            "titulo": "¿Turno noche?", "texto": TEXTO,
            "relacion": "aspirante", "normas": "on", **extra}


class ComunidadTests:
    def test_publicar_requiere_sesion(self, client):
        respuesta = client.post(reverse("web:comunidad_publicar"),
                                _datos_consulta())
        assert respuesta.status_code == 302
        assert reverse("web:ingresar") in respuesta.url
        assert not Publicacion.objects.exists()

    def test_publicar_consulta(self, client, estudiante):
        client.force_login(estudiante)
        respuesta = client.post(reverse("web:comunidad_publicar"),
                                _datos_consulta())
        assert respuesta.status_code == 302
        publicacion = Publicacion.objects.get()
        assert publicacion.estado == Publicacion.Estado.PENDIENTE

        # El autor la ve "En moderación"; otra persona no la ve.
        contenido = client.get(reverse("web:comunidad")).content.decode()
        assert "¿Turno noche?" in contenido and "En moderación" in contenido
        client.logout()
        assert "¿Turno noche?" not in client.get(
            reverse("web:comunidad")
        ).content.decode()

    def test_formulario_invalido_reabre_el_dialogo(self, client, estudiante):
        client.force_login(estudiante)
        respuesta = client.post(reverse("web:comunidad_publicar"),
                                _datos_consulta(normas="", texto="corto"))
        assert respuesta.status_code == 400
        assert respuesta.context["abrir_formulario"]
        assert "data-abrir-al-cargar" in respuesta.content.decode()

    def test_resena_desde_el_sitio(self, client, estudiante, instituto):
        client.force_login(estudiante)
        client.post(reverse("web:comunidad_publicar"), _datos_consulta(
            tipo="resena", categoria="", instituto=instituto.pk, puntaje="4",
        ))
        resena = Publicacion.objects.get()
        assert (resena.tipo, resena.puntaje, resena.instituto) == (
            "resena", 4, instituto,
        )

    def test_votar_y_denunciar(self, client, estudiante, administradora):
        publicacion = Publicacion.objects.create(
            autor=administradora, tipo="consulta", categoria="cursada",
            relacion="egresado", titulo="Pregunta", texto=TEXTO,
            estado=Publicacion.Estado.PUBLICADA,
        )
        client.force_login(estudiante)
        client.post(reverse("web:comunidad_votar", args=[publicacion.pk]))
        assert publicacion.votos.count() == 1
        client.post(reverse("web:comunidad_denunciar",
                            args=[publicacion.pk]))
        assert publicacion.denuncias.count() == 1

    def test_no_se_vota_lo_no_publicado(self, client, estudiante):
        publicacion = Publicacion.objects.create(
            autor=estudiante, tipo="consulta", categoria="cursada",
            relacion="aspirante", titulo="Pendiente", texto=TEXTO,
        )
        client.force_login(estudiante)
        respuesta = client.post(
            reverse("web:comunidad_votar", args=[publicacion.pk])
        )
        assert respuesta.status_code == 404

    def test_redireccion_segura(self, client, estudiante, administradora):
        publicacion = Publicacion.objects.create(
            autor=administradora, tipo="consulta", categoria="cursada",
            relacion="egresado", titulo="Pregunta", texto=TEXTO,
            estado=Publicacion.Estado.PUBLICADA,
        )
        client.force_login(estudiante)
        respuesta = client.post(
            reverse("web:comunidad_votar", args=[publicacion.pk]),
            {"next": "https://sitio-malicioso.example/"},
        )
        assert respuesta.url.startswith(reverse("web:comunidad"))


class PanelTests:
    def test_solo_equipo(self, client, estudiante):
        visitante = client.get(reverse("web:panel"))
        assert visitante.status_code == 302
        assert visitante.url.startswith(reverse("web:ingresar"))
        client.force_login(estudiante)
        respuesta = client.get(reverse("web:panel"))
        assert respuesta.status_code == 302
        assert respuesta.url == reverse("web:inicio")
        # Tampoco puede publicar por POST.
        assert client.post(reverse("web:panel")).url == reverse("web:inicio")

    def test_pestana_oculta_fuera_del_equipo(self, client, estudiante):
        assert "Panel admin" not in client.get("/").content.decode()
        client.force_login(estudiante)
        assert "Panel admin" not in client.get("/").content.decode()

    def test_resumen_y_filtros(self, cliente_admin, carrera, instituto,
                               fuente):
        Carrera.objects.create(instituto=instituto, nombre="Incompleta",
                               fuente=fuente)
        respuesta = cliente_admin.get(reverse("web:panel"))
        assert respuesta.status_code == 200
        assert respuesta.context["resumen"] == {
            "borradores": 2, "publicadas": 0, "incompletas": 1,
        }
        filtrada = cliente_admin.get(reverse("web:panel"),
                                     {"incompletas": "1"})
        assert [c.nombre for c in filtrada.context["pagina"]] == [
            "Incompleta"
        ]
        assert "Panel admin" in respuesta.content.decode()  # pestaña

    def test_publicar_desde_el_panel(self, cliente_admin, carrera,
                                     instituto, fuente, administradora):
        incompleta = Carrera.objects.create(
            instituto=instituto, nombre="Incompleta", fuente=fuente
        )
        respuesta = cliente_admin.post(
            reverse("web:panel"),
            {"carreras": [carrera.pk, incompleta.pk]},
        )
        assert respuesta.status_code == 302
        carrera.refresh_from_db()
        incompleta.refresh_from_db()
        assert carrera.estado == Carrera.Estado.PUBLICADA
        assert carrera.verificado_en is not None
        assert incompleta.estado == Carrera.Estado.BORRADOR
        # Misma auditoría que el Django Admin.
        assert Auditoria.objects.filter(
            entidad="catalogo.Carrera", entidad_id=carrera.pk,
            campo="estado", admin=administradora,
        ).exists()

    def test_publicar_una_fila_ignora_las_marcadas(
        self, cliente_admin, carrera, instituto, area, fuente
    ):
        otra = Carrera.objects.create(
            instituto=instituto, area=area, nombre="Enfermería",
            titulo="Enfermero/a", duracion_anios=3, fuente=fuente,
        )
        cliente_admin.post(
            reverse("web:panel"),
            {"carreras": [otra.pk], "publicar_una": carrera.pk},
        )
        carrera.refresh_from_db()
        otra.refresh_from_db()
        assert carrera.estado == Carrera.Estado.PUBLICADA
        assert otra.estado == Carrera.Estado.BORRADOR
        respuesta = cliente_admin.get(reverse("web:panel"),
                                      {"estado": "publicada"})
        assert respuesta.context["resumen"]["publicadas"] == 1
        assert [c.pk for c in respuesta.context["pagina"]] == [carrera.pk]

    @pytest.mark.parametrize(
        "orden, esperado",
        [("nombre", ["Analista de Sistemas", "Zoología"]),
         ("-nombre", ["Zoología", "Analista de Sistemas"])],
    )
    def test_orden_alfabetico(self, cliente_admin, carrera, instituto,
                              fuente, orden, esperado):
        Carrera.objects.create(instituto=instituto, nombre="Zoología",
                               fuente=fuente)
        respuesta = cliente_admin.get(reverse("web:panel"), {"orden": orden})
        assert [c.nombre for c in respuesta.context["pagina"]] == esperado
