"""Pruebas de las páginas públicas del sitio (RF04, RF05, CU03, CU04)."""
import pytest

from django.urls import reverse

from apps.catalogo.models import Carrera, Instituto

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "nombre", ["inicio", "buscar", "test_vocacional", "terminos", "privacidad"]
)
def test_paginas_publicas(client, nombre):
    respuesta = client.get(reverse(f"web:{nombre}"))
    assert respuesta.status_code == 200
    assert b"dist/estuguia.css" in respuesta.content


def test_inicio_sin_funciones_fuera_del_mvp(client):
    contenido = client.get(reverse("web:inicio")).content.decode()
    for texto in ["Comunidad", "Chatbot", "Parciales", "reseña"]:
        assert texto not in contenido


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
