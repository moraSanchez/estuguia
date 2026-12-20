"""Tope de consultas por pantalla y datos que se leen agrupados.

Cada consulta es un viaje a una base lejana. Si un cambio supera el tope,
conviene agrupar o precargar antes que subirlo.
"""
from datetime import date

import pytest
from rest_framework.test import APIClient

from django.core.cache import caches
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Convenio
from apps.comunidad import selectors as comunidad
from apps.comunidad.models import (
    Denuncia,
    DenunciaRespuesta,
    Publicacion,
    PublicacionGuardada,
    Respuesta,
    Voto,
)
from apps.cuentas.models import AvatarUsuario
from apps.estadisticas.models import AccesoInstitucional, EventoUso
from apps.interacciones.models import Favorito, Lead, MensajeLead

pytestmark = pytest.mark.django_db

NAVEGADOR = {"HTTP_USER_AGENT": "Mozilla/5.0 (Windows NT 10.0) Chrome/130"}


@pytest.fixture(autouse=True)
def con_cache(settings):
    settings.CATALOGO_CACHE_SEGUNDOS = 300
    settings.LISTAS_CACHE_SEGUNDOS = 3600
    caches["catalogo"].clear()
    yield
    caches["catalogo"].clear()


@pytest.fixture
def otra(django_user_model):
    return django_user_model.objects.create_user(
        email="otra@example.com", password="clave-segura-123", nombre="Ana"
    )


@pytest.fixture
def con_zona(estudiante, localidad):
    estudiante.localidad = localidad
    estudiante.save()
    return estudiante


@pytest.fixture
def lector(django_user_model, instituto):
    usuario = django_user_model.objects.create_user(
        email="lector@example.com", password="clave-segura-123",
        nombre="Lectora", rol="lector_institucional",
    )
    AccesoInstitucional.objects.create(
        usuario=usuario, instituto=instituto, activo=True
    )
    return usuario


def publicar(autor, **datos):
    return Publicacion.objects.create(**{
        "autor": autor, "tipo": "consulta", "categoria": "cursada",
        "titulo": "¿Turno noche?", "texto": "Quiero saber.",
        "relacion": "aspirante", "estado": "publicada", **datos,
    })


def responder(publicacion, autor, **datos):
    return Respuesta.objects.create(**{
        "publicacion": publicacion, "autor": autor, "texto": "Sí.",
        "relacion": "estudiante", "estado": "publicada", **datos,
    })


def consultas(pedir):
    """Consultas del segundo pedido, con la caché ya cargada."""
    assert pedir().status_code == 200
    EventoUso.objects.all().delete()
    with CaptureQueriesContext(connection) as capturadas:
        assert pedir().status_code == 200
    return len(capturadas)


class TopesTests:
    @pytest.mark.parametrize("ruta, tope", [
        ("web:inicio", 3),
        ("web:buscar", 6),
        ("web:comunidad", 6),
        ("web:ficha_carrera", 7),
        ("web:ficha_instituto", 7),
    ])
    def test_web_con_sesion(
        self, client, con_zona, otra, publicada, ruta, tope
    ):
        responder(publicar(otra), otra)
        client.force_login(con_zona)
        pk = {"web:ficha_carrera": publicada.pk,
              "web:ficha_instituto": publicada.instituto_id}.get(ruta)
        url = reverse(ruta, args=[pk] if pk else [])
        assert consultas(lambda: client.get(url, **NAVEGADOR)) <= tope

    @pytest.mark.parametrize("ruta, tope", [
        ("api:catalogo:inicio", 0),
        ("api:catalogo:carrera-list", 3),
        ("api:catalogo:carrera-detail", 4),
        ("api:catalogo:instituto-detail", 4),
        ("api:comunidad:publicaciones", 3),
    ])
    def test_app_con_sesion(self, con_zona, otra, publicada, ruta, tope):
        """Sin contar la de la cuenta, que acá no se lee de la base."""
        responder(publicar(otra), otra)
        api = APIClient()
        api.force_authenticate(con_zona)
        pk = {"api:catalogo:carrera-detail": publicada.pk,
              "api:catalogo:instituto-detail": publicada.instituto_id,
              }.get(ruta)
        url = reverse(ruta, args=[pk] if pk else [])
        assert consultas(lambda: api.get(url, **NAVEGADOR)) <= tope

    @pytest.mark.parametrize("ruta, tope", [
        ("web:panel_instituto", 13), ("web:panel_instituto_consultas", 4),
    ])
    def test_instituto(self, client, lector, publicada, ruta, tope):
        client.force_login(lector)
        assert consultas(lambda: client.get(reverse(ruta))) <= tope

    def test_moderacion(self, cliente_admin, estudiante):
        publicar(estudiante, estado="pendiente")
        url = reverse("web:panel_moderacion")
        assert consultas(lambda: cliente_admin.get(url)) <= 8


class ComunidadTests:
    def test_marca_solo_lo_propio(self, estudiante, otra):
        mia, ajena = publicar(otra), publicar(otra)
        r_mia, r_ajena = responder(mia, otra), responder(mia, otra)
        for persona, p, r in ((estudiante, mia, r_mia),
                              (otra, ajena, r_ajena)):
            Voto.objects.create(publicacion=p, usuario=persona)
            PublicacionGuardada.objects.create(
                publicacion=p, usuario=persona
            )
            Denuncia.objects.create(publicacion=p, usuario=persona)
            DenunciaRespuesta.objects.create(respuesta=r, usuario=persona)

        lista = list(comunidad.publicaciones(estudiante))
        assert comunidad.marcas(lista) == {
            "votadas": {mia.pk}, "guardadas": {mia.pk},
            "denunciadas": {mia.pk},
            "respuestas_denunciadas": {r_mia.pk},
        }
        assert {p.cantidad_votos for p in lista} == {1}
        sin_sesion = comunidad.marcas(list(comunidad.publicaciones()))
        assert not any(sin_sesion.values())

    def test_foto_solo_con_aportes_a_la_vista(self, estudiante, otra):
        foto = AvatarUsuario.objects.create(usuario=otra, imagen=b"x")
        assert comunidad.foto_de_autor(otra.pk, estudiante) is None
        assert comunidad.foto_de_autor(otra.pk, otra) == foto
        oculta = publicar(otra, estado="oculta")
        responder(oculta, otra)
        assert comunidad.foto_de_autor(otra.pk) is None
        responder(publicar(estudiante), otra)
        assert comunidad.foto_de_autor(otra.pk) == foto


class ModeracionTests:
    def test_contadores(self, estudiante, otra):
        publicar(estudiante, estado="pendiente")
        publicar(estudiante, estado="oculta")
        denunciada = publicar(estudiante)
        # Dos denuncias a una misma publicación cuentan una vez.
        for persona in (estudiante, otra):
            Denuncia.objects.create(publicacion=denunciada, usuario=persona)
        Denuncia.objects.create(
            publicacion=publicar(estudiante), usuario=otra, revisada=True
        )
        assert comunidad.resumen_moderacion() == {
            "pendientes": 1, "denunciadas": 1, "ocultas": 1,
            "respuestas": 0, "por_revisar": 2,
        }
        for filtro, cantidad in (("denunciadas", 1), ("publicadas", 2)):
            pagina = comunidad.pagina_moderacion(filtro)["pagina"]
            assert pagina.paginator.count == cantidad
            assert len(pagina.object_list) == cantidad


class FichasTests:
    def test_datos_de_la_persona_y_del_instituto(
        self, client, estudiante, otra, publicada, settings
    ):
        settings.ESTADISTICAS_UMBRAL_MINIMO = 2
        for persona in (estudiante, otra):
            Favorito.objects.create(usuario=persona, carrera=publicada)
        Convenio.objects.create(
            instituto=publicada.instituto, tipo="captacion",
            estado="vigente", email_contacto="a@example.com",
            fecha_inicio=date(2026, 1, 1),
        )
        lead = Lead.objects.create(
            usuario=estudiante, carrera=publicada,
            estado=Lead.Estado.ENVIADO,
        )
        url = reverse("web:ficha_carrera", args=[publicada.pk])
        anonima = client.get(url).context
        assert anonima["interesados"] == 2
        assert anonima["acepta_leads"]
        assert not anonima["es_favorita"]
        assert anonima["lead_activo"] is None

        client.force_login(estudiante)
        propia = client.get(url).context
        assert propia["es_favorita"]
        assert propia["lead_activo"] == lead

        Lead.objects.update(estado=Lead.Estado.REVOCADO)
        Convenio.objects.update(estado="vencido")
        despues = client.get(url).context
        assert despues["lead_activo"] is None
        assert not despues["acepta_leads"]
        instituto = client.get(reverse(
            "web:ficha_instituto", args=[publicada.instituto_id]
        )).context
        assert instituto["interesados"] == 2
        assert not instituto["acepta_leads"]


class PanelInstitutoTests:
    def test_pendientes_de_la_barra(
        self, client, lector, estudiante, otra, publicada
    ):
        """La barra cuenta lo mismo en el listado que en el resto."""
        for persona, estado in ((estudiante, Lead.Estado.ENVIADO),
                                (otra, Lead.Estado.VISTO)):
            lead = Lead.objects.create(
                usuario=persona, carrera=publicada, estado=estado,
                consentimiento_en=timezone.now(),
            )
        mensaje = MensajeLead.objects.create(
            lead=lead, remitente_tipo="estudiante", cuerpo="Hola"
        )
        client.force_login(lector)
        bandeja = reverse("web:panel_instituto_consultas")
        for esperadas in (2, 1):
            listado = client.get(bandeja)
            panel = client.get(reverse("web:panel_instituto"))
            assert panel.context["consultas_pendientes"] == esperadas
            for pagina in (listado, panel):
                assert f"({esperadas} pendiente" in pagina.content.decode()
            mensaje.leido_en = timezone.now()
            mensaje.save()
