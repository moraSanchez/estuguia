"""Pruebas de la API del catálogo que usa la app Android (Bloque 3).

Inicio, opciones del buscador, popularidad, campos nuevos del listado y
de las fichas, favoritos y solicitud de información (RF04, RF05, RF09,
RF10, RF13, CU03, CU04, CU08).
"""
from datetime import date

import pytest

from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import (
    Carrera,
    Convenio,
    Localidad,
    OfertaSede,
    Sede,
)
from apps.estadisticas.models import EventoUso
from apps.interacciones.models import Favorito, Lead

pytestmark = pytest.mark.django_db

CARRERAS = reverse("api:catalogo:carrera-list")
INICIO = reverse("api:catalogo:inicio")
FILTROS = reverse("api:catalogo:filtros")
TENDENCIAS = reverse("api:catalogo:tendencias")
# Navegador de la app: no es un bot, así que cuenta en las estadísticas.
APP = {"HTTP_USER_AGENT": "EstuGuiaAndroid/1.0 (Linux; Android 15)"}


def ficha_carrera(pk):
    return reverse("api:catalogo:carrera-detail", args=[pk])


def ficha_instituto(pk):
    return reverse("api:catalogo:instituto-detail", args=[pk])


def favorito(pk):
    return reverse("api:catalogo:carrera-favorito", args=[pk])


def solicitar(pk):
    return reverse("api:catalogo:carrera-solicitar-informacion", args=[pk])


@pytest.fixture
def publicada(carrera, sede):
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    OfertaSede.objects.create(
        carrera=carrera, sede=sede,
        modalidad=OfertaSede.Modalidad.PRESENCIAL, turnos="noche",
    )
    return carrera


@pytest.fixture
def convenio(publicada):
    return Convenio.objects.create(
        instituto=publicada.instituto,
        tipo=Convenio.Tipo.PILOTO,
        email_contacto="admisiones@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )


# ---------------------------------------------------------------------
# Inicio, filtros y tendencias
# ---------------------------------------------------------------------
class InicioTests:
    def test_devuelve_lo_mismo_que_la_portada_web(self, api, publicada):
        datos = api.get(INICIO).data

        assert datos["total_publicadas"] == 1
        assert len(datos["burbujas"]) == 6
        assert datos["burbujas"][1] == {
            "texto": "Enfermería", "etiqueta": "Enfermería",
            "tono": "emerald",
        }
        assert datos["areas"] == [
            {"id": publicada.area_id, "nombre": "Tecnología",
             "codigo_riasec": "IR", "cantidad": 1},
        ]
        assert [c["id"] for c in datos["destacadas"]] == [publicada.id]
        assert datos["destacadas"][0]["instituto"]["nombre"] == (
            "Instituto de Prueba"
        )
        # Sin actividad suficiente, la popularidad viene vacía (umbral).
        assert datos["mas_guardadas"] == []
        assert datos["en_tendencia"] == []
        assert datos["zona_tendencia"] == {"nombre": "CABA y GBA"}
        assert "contacto_email" in datos

    def test_zona_de_tendencia_es_la_localidad_del_perfil(
        self, api_logueada, estudiante, localidad
    ):
        estudiante.localidad = localidad
        estudiante.save()
        datos = api_logueada.get(INICIO).data
        assert datos["zona_tendencia"] == {"nombre": "CABA"}


class FiltrosTests:
    def test_opciones_iguales_al_buscador_web(self, api, publicada):
        datos = api.get(FILTROS).data

        assert [g["nombre"] for g in datos["grupos"]] == [
            "provincia", "modalidad", "duracion", "turno", "gestion",
        ]
        zona = datos["grupos"][0]
        assert zona["titulo"] == "Zona"
        assert zona["opciones"][1] == {
            "valor": "Buenos Aires", "etiqueta": "GBA / Prov. Buenos Aires",
        }
        assert datos["grupos"][2]["opciones"][0] == {
            "valor": "hasta_2", "etiqueta": "Hasta 2 años",
        }
        assert datos["areas"][0]["cantidad"] == 1
        assert [o["valor"] for o in datos["ordenes"]] == [
            "nombre", "-nombre", "instituto", "-instituto",
            "duracion", "-duracion",
        ]


def test_tendencias_usa_la_provincia_filtrada(api):
    assert api.get(TENDENCIAS, {"provincia": "CABA"}).data == {
        "zona": {"nombre": "CABA"}, "carreras": [],
    }
    assert api.get(TENDENCIAS).data["zona"] == {"nombre": "CABA y GBA"}


# ---------------------------------------------------------------------
# Listado
# ---------------------------------------------------------------------
class ListadoTests:
    def test_pagina_de_12_con_ubicacion_e_insignias(
        self, api, publicada, instituto, area, fuente, sede
    ):
        for numero in range(12):
            otra = Carrera.objects.create(
                instituto=instituto, area=area, nombre=f"Carrera {numero}",
                titulo="X", duracion_anios=2, fuente=fuente,
                estado=Carrera.Estado.PUBLICADA,
            )
            OfertaSede.objects.create(carrera=otra, sede=sede)

        datos = api.get(CARRERAS).data

        assert datos["count"] == 13
        assert len(datos["results"]) == 12
        tarjeta = datos["results"][0]
        assert tarjeta["ubicacion"] == {
            "localidad": "Palermo", "partido": "CABA",
        }
        assert tarjeta["insignia_guardada"] is False
        assert tarjeta["insignia_tendencia"] is False

    def test_sin_sedes_la_ubicacion_es_null(
        self, api, instituto, area, fuente
    ):
        Carrera.objects.create(
            instituto=instituto, area=area, nombre="Sin sede", titulo="X",
            duracion_anios=2, fuente=fuente, estado=Carrera.Estado.PUBLICADA,
        )
        assert api.get(CARRERAS).data["results"][0]["ubicacion"] is None

    def test_zona_caba_incluye_el_nombre_completo_del_padron(
        self, api, publicada, instituto
    ):
        oficial = Localidad.objects.create(
            nombre="Recoleta", partido="Comuna 2",
            provincia="Ciudad Autónoma de Buenos Aires",
        )
        sede = Sede.objects.create(
            instituto=instituto, direccion="Calle 2", localidad=oficial
        )
        otra = Carrera.objects.create(
            instituto=instituto, area=publicada.area, nombre="Diseño",
            titulo="X", duracion_anios=2, fuente=publicada.fuente,
            estado=Carrera.Estado.PUBLICADA,
        )
        OfertaSede.objects.create(carrera=otra, sede=sede)

        ids = [c["id"] for c in api.get(
            CARRERAS, {"provincia": "CABA"}
        ).data["results"]]
        assert ids == [publicada.id, otra.id]

    def test_registra_la_busqueda_pero_no_las_sugerencias(
        self, api, publicada
    ):
        api.get(CARRERAS, {"q": "analista"}, **APP)
        api.get(CARRERAS, {"q": "ana", "page_size": 5}, **APP)
        api.get(CARRERAS, {"q": "analista", "page": 2}, **APP)

        assert EventoUso.objects.filter(
            tipo=EventoUso.Tipo.BUSQUEDA
        ).count() == 1


# ---------------------------------------------------------------------
# Fichas
# ---------------------------------------------------------------------
class FichaCarreraTests:
    def test_sin_sesion(self, api, publicada):
        datos = api.get(ficha_carrera(publicada.pk)).data

        assert datos["es_favorita"] is False
        assert datos["lead_activo"] is None
        assert datos["acepta_leads"] is False
        assert datos["interesados"] is None
        assert datos["umbral"] == 10
        assert datos["insignia_guardada"] is False
        assert datos["instituto"]["sitio_web"] == ""

    def test_registra_la_vista(self, api, publicada):
        api.get(ficha_carrera(publicada.pk), **APP)
        api.get(ficha_carrera(publicada.pk), **APP)  # mismo día: una
        assert EventoUso.objects.filter(
            tipo=EventoUso.Tipo.VISTA_CARRERA, carrera=publicada
        ).count() == 1

    def test_con_favorito_y_solicitud(
        self, api_logueada, estudiante, publicada, convenio
    ):
        Favorito.objects.create(usuario=estudiante, carrera=publicada)
        api_logueada.post(
            solicitar(publicada.pk), {"consentimiento": True}, format="json"
        )

        datos = api_logueada.get(ficha_carrera(publicada.pk)).data

        assert datos["es_favorita"] is True
        assert datos["acepta_leads"] is True
        assert datos["lead_activo"]["estado"] == Lead.Estado.ENVIADO
        assert datos["lead_activo"]["consentimiento_en"]

    def test_interesados_desde_el_umbral(
        self, api, publicada, django_user_model, settings
    ):
        settings.ESTADISTICAS_UMBRAL_MINIMO = 2
        for numero in range(2):
            usuario = django_user_model.objects.create_user(
                email=f"u{numero}@example.com", password="x", nombre="U",
            )
            Favorito.objects.create(usuario=usuario, carrera=publicada)

        datos = api.get(ficha_carrera(publicada.pk)).data
        assert datos["interesados"] == 2
        assert datos["umbral"] == 2


def test_interes_del_instituto_sin_umbral(api, publicada, django_user_model,
                                          settings):
    """El instituto muestra el total; la carrera conserva el umbral."""
    settings.ESTADISTICAS_UMBRAL_MINIMO = 10
    otra = Carrera.objects.create(
        instituto=publicada.instituto, area=publicada.area, nombre="Otra",
        titulo="Otra", duracion_anios=2, fuente=publicada.fuente,
        estado=Carrera.Estado.PUBLICADA, verificado_en=timezone.now(),
    )
    usuarios = [
        django_user_model.objects.create_user(
            email=f"i{numero}@example.com", password="x", nombre="I",
        )
        for numero in range(2)
    ]
    for usuario in usuarios:
        Favorito.objects.create(usuario=usuario, carrera=publicada)
    # La misma persona con dos carreras cuenta una vez.
    Favorito.objects.create(usuario=usuarios[0], carrera=otra)

    instituto = api.get(ficha_instituto(publicada.instituto_id)).data
    assert instituto["interesados"] == 2
    assert api.get(ficha_carrera(publicada.pk)).data["interesados"] is None


def test_ficha_de_instituto(api, publicada, convenio):
    datos = api.get(ficha_instituto(publicada.instituto_id), **APP).data

    assert datos["acepta_leads"] is True
    # Total sin umbral, como la ficha del sitio: 0 todavía.
    assert datos["interesados"] == 0
    assert datos["umbral"] == 10
    assert EventoUso.objects.filter(
        tipo=EventoUso.Tipo.VISTA_INSTITUTO
    ).count() == 1


# ---------------------------------------------------------------------
# Favoritos (RF09)
# ---------------------------------------------------------------------
class FavoritoTests:
    def test_pide_sesion(self, api, publicada):
        assert api.post(favorito(publicada.pk)).status_code == 401

    def test_guardar_y_quitar_es_idempotente(
        self, api_logueada, estudiante, publicada
    ):
        for _ in range(2):
            respuesta = api_logueada.post(favorito(publicada.pk))
            assert respuesta.status_code == 200
            assert respuesta.data == {"es_favorita": True}
        assert Favorito.objects.filter(usuario=estudiante).count() == 1

        for _ in range(2):
            respuesta = api_logueada.delete(favorito(publicada.pk))
            assert respuesta.data == {"es_favorita": False}
        assert not Favorito.objects.filter(usuario=estudiante).exists()

    def test_carrera_no_publicada(self, api_logueada, carrera):
        assert api_logueada.post(favorito(carrera.pk)).status_code == 404


# ---------------------------------------------------------------------
# Solicitud de información (RF10, CU08)
# ---------------------------------------------------------------------
class SolicitudTests:
    def test_pide_sesion(self, api, publicada, convenio):
        respuesta = api.post(
            solicitar(publicada.pk), {"consentimiento": True}, format="json"
        )
        assert respuesta.status_code == 401

    def test_sin_convenio(self, api_logueada, publicada):
        respuesta = api_logueada.post(
            solicitar(publicada.pk), {"consentimiento": True}, format="json"
        )
        assert respuesta.status_code == 400
        assert respuesta.data["code"] == "solicitud_no_permitida"
        assert "canales oficiales" in respuesta.data["detail"]

    def test_sin_consentimiento(self, api_logueada, publicada, convenio):
        respuesta = api_logueada.post(
            solicitar(publicada.pk), {"consentimiento": False},
            format="json",
        )
        assert respuesta.status_code == 400
        assert respuesta.data["code"] == "solicitud_no_permitida"
        assert not Lead.objects.exists()

    def test_crea_la_solicitud_una_sola_vez(
        self, api_logueada, estudiante, publicada, convenio, mailoutbox
    ):
        cuerpo = {"consentimiento": True, "consulta": "¿Hay turno noche?"}
        primera = api_logueada.post(
            solicitar(publicada.pk), cuerpo, format="json"
        )
        assert primera.status_code == 201
        assert primera.data["creado"] is True
        assert primera.data["envio_simulado"] is False
        assert primera.data["lead"]["estado"] == Lead.Estado.ENVIADO
        lead = Lead.objects.get(usuario=estudiante)
        assert lead.mensajes.get().cuerpo == "¿Hay turno noche?"
        assert len(mailoutbox) == 1

        segunda = api_logueada.post(
            solicitar(publicada.pk), cuerpo, format="json"
        )
        assert segunda.status_code == 200
        assert segunda.data["creado"] is False
        assert Lead.objects.count() == 1

    def test_envio_simulado(
        self, api_logueada, publicada, convenio, mailoutbox, settings
    ):
        settings.LEADS_ENVIO_SIMULADO = True
        respuesta = api_logueada.post(
            solicitar(publicada.pk), {"consentimiento": True}, format="json"
        )
        assert respuesta.status_code == 201
        assert respuesta.data["envio_simulado"] is True
        assert respuesta.data["lead"]["estado"] == Lead.Estado.ENVIADO
        assert mailoutbox == []


# ---------------------------------------------------------------------
# Datos de la barra superior en el perfil
# ---------------------------------------------------------------------
def test_perfil_trae_los_datos_de_la_barra_superior(api_logueada):
    datos = api_logueada.get(reverse("api:perfil:detalle")).data

    assert datos["nombre_para_mostrar"] == "Luna"
    assert datos["iniciales"] == "L"
    assert datos["tiene_avatar"] is False
    assert datos["consultas_sin_leer"] == 0
