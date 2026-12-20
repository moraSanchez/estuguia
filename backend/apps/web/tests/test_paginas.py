"""Pruebas de las páginas públicas del sitio (RF04, RF05, CU03, CU04)."""
from datetime import date

import pytest

from django.urls import reverse

from apps.catalogo.models import Carrera, Convenio, Instituto

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "nombre",
    ["inicio", "buscar", "comunidad", "terminos", "privacidad"],
)
def test_paginas_publicas(client, nombre):
    respuesta = client.get(reverse(f"web:{nombre}"))
    assert respuesta.status_code == 200
    assert b"dist/estuguia.css" in respuesta.content


def test_barra_de_pestanas_del_wireframe(client):
    """Pestañas del wireframe (decisión 04: Comunidad incluida).

    El panel solo se muestra al equipo, y siguen fuera de alcance el
    asistente con IA (chatbot) y los apuntes (Fase 3).
    """
    contenido = client.get(reverse("web:inicio")).content.decode()
    for texto in ["Inicio", "Buscar carreras", "Test vocacional",
                  "Comunidad"]:
        assert texto in contenido
    assert reverse("web:panel") not in contenido
    for texto in ["Chatbot", "Parciales", "Apuntes"]:
        assert texto not in contenido


def test_pestana_activa(client):
    respuesta = client.get(reverse("web:comunidad"))
    assert respuesta.context["pestana"] == "comunidad"
    assert 'class="nav-pestana activa" aria-current="page"' in (
        respuesta.content.decode()
    )


def test_inicio_con_carreras_reales(client, publicada):
    respuesta = client.get(reverse("web:inicio"))
    contenido = respuesta.content.decode()
    assert respuesta.context["total_publicadas"] == 1
    assert "Analista de Sistemas" in contenido
    assert reverse("web:ficha_carrera", args=[publicada.pk]) in contenido


def test_buscar_agrupa_por_instituto_y_filtra_por_area(
    client, publicada, instituto, area
):
    respuesta = client.get(reverse("web:buscar"), {"area": area.pk})
    [grupo] = respuesta.context["institutos"]
    assert grupo["instituto"] == instituto
    assert grupo["carreras"] == [publicada]
    assert respuesta.context["area_elegida"] == area.pk


def test_buscar_zona_caba_incluye_nombre_oficial(client, publicada, sede):
    # El padrón guarda CABA como "Ciudad Autónoma de Buenos Aires".
    sede.localidad.provincia = "Ciudad Autónoma de Buenos Aires"
    sede.localidad.save()
    respuesta = client.get(reverse("web:buscar"), {"provincia": "CABA"})
    assert respuesta.context["total"] == 1


def test_test_vocacional_sin_banco_usa_referencia(client, estudiante):
    client.force_login(estudiante)
    respuesta = client.get(reverse("web:test_vocacional"))
    assert respuesta.context["total_preguntas"] == 12
    assert len(respuesta.context["bloques"]) == 3  # 3 bloques de 4
    assert b'name="r11"' in respuesta.content


def test_buscar_muestra_solo_publicadas(client, publicada, instituto, area,
                                        fuente):
    Carrera.objects.create(
        instituto=instituto, area=area, nombre="Carrera en borrador",
        titulo="X", duracion_anios=1, fuente=fuente,
    )
    respuesta = client.get(reverse("web:buscar"))

    contenido = respuesta.content.decode()
    assert "Analista de Sistemas" in contenido
    assert "Carrera en borrador" not in contenido
    assert respuesta.context["total"] == 1


@pytest.mark.parametrize(
    "params, encuentra",
    [
        ("q=analista", True),
        ("q=enfermeria", False),
        ("modalidad=a_distancia&modalidad=presencial", True),
        ("modalidad=a_distancia", False),
        ("turno=noche&turno=tarde", True),
        ("provincia=CABA", True),
        ("provincia=Buenos+Aires", False),
        ("duracion=2_a_3", True),
        ("duracion=hasta_2&duracion=mas_de_3", False),
        ("gestion=privada", True),
    ],
)
def test_buscar_con_filtros(client, publicada, params, encuentra):
    respuesta = client.get(f"{reverse('web:buscar')}?{params}")
    assert respuesta.context["total"] == (1 if encuentra else 0)


def test_buscar_marca_las_casillas_elegidas(client, publicada):
    respuesta = client.get(
        reverse("web:buscar"), {"modalidad": "presencial"}
    )
    modalidad = next(
        g for g in respuesta.context["grupos"] if g["nombre"] == "modalidad"
    )
    marcadas = [o["valor"] for o in modalidad["opciones"] if o["marcada"]]
    assert marcadas == ["presencial"]


def test_buscar_con_filtro_invalido_no_falla(client, publicada):
    respuesta = client.get(reverse("web:buscar"), {"modalidad": "otra"})
    assert respuesta.status_code == 200
    assert respuesta.context["filtros_invalidos"]
    assert respuesta.context["total"] == 1  # se ignora el filtro


def test_ficha_de_carrera(client, publicada):
    respuesta = client.get(reverse("web:ficha_carrera", args=[publicada.pk]))

    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert "Analista de Sistemas" in contenido
    assert "Av. Siempre Viva 123" in contenido
    assert "Presencial" in contenido
    assert "https://instituto.example/carreras" in contenido  # fuente
    assert "Pendiente de actualización" not in contenido


def test_ficha_de_borrador_da_404(client, carrera):
    respuesta = client.get(reverse("web:ficha_carrera", args=[carrera.pk]))
    assert respuesta.status_code == 404


def test_ficha_de_instituto(client, publicada, instituto):
    instituto.telefono = "11 5555-0000"
    instituto.save()
    respuesta = client.get(reverse("web:ficha_instituto", args=[instituto.pk]))

    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert "Analista de Sistemas" in contenido
    assert "11 5555-0000" in contenido


def test_instituto_sin_carreras_publicadas_da_404(client):
    instituto = Instituto.objects.create(nombre="Vacío", gestion="privada")
    respuesta = client.get(reverse("web:ficha_instituto", args=[instituto.pk]))
    assert respuesta.status_code == 404


@pytest.mark.parametrize("orden", ["instituto", "-instituto", "-nombre"])
def test_buscar_acepta_orden_alfabetico(client, publicada, orden):
    respuesta = client.get(reverse("web:buscar"), {"orden": orden})
    assert respuesta.context["orden"] == orden
    assert respuesta.context["total"] == 1


def test_sin_insignia_de_convenio(client, publicada, instituto):
    """Se da por hecho que los institutos cargados tienen convenio."""
    instituto.convenio_activo = True
    instituto.save()
    Convenio.objects.create(
        instituto=instituto,
        tipo=Convenio.Tipo.CAPTACION,
        email_contacto="admisiones@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )
    for url in [
        reverse("web:buscar"),
        reverse("web:ficha_instituto", args=[instituto.pk]),
        reverse("web:ficha_carrera", args=[publicada.pk]),
    ]:
        html = client.get(url).content.decode()
        assert instituto.nombre in html
        for texto in ["recibe consultas", "con convenio"]:
            assert texto not in html.lower()
