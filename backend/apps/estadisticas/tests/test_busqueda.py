"""Evento de búsqueda anónimo en /buscar/ (CU03, postcondición)."""
import pytest

from django.urls import reverse

from apps.estadisticas.models import EventoUso

from .conftest import NAVEGADOR

pytestmark = pytest.mark.django_db
BUSQUEDA = EventoUso.Tipo.BUSQUEDA


def buscar(client, **parametros):
    return client.get(
        reverse("web:buscar"), parametros, HTTP_USER_AGENT=NAVEGADOR
    )


class EventoBusquedaTests:
    def test_registra_cada_busqueda_con_texto(self, client, publicada):
        buscar(client, q="sistemas")
        buscar(client, q="enfermería")
        assert EventoUso.objects.filter(tipo=BUSQUEDA).count() == 2

    def test_registra_busqueda_solo_con_filtros(self, client, publicada):
        buscar(client, modalidad="presencial")
        assert EventoUso.objects.filter(tipo=BUSQUEDA).count() == 1

    def test_el_evento_es_anonimo(self, client, publicada, estudiante):
        client.force_login(estudiante)
        buscar(client, q="sistemas")
        evento = EventoUso.objects.get(tipo=BUSQUEDA)
        assert evento.usuario is None
        assert evento.carrera is None
        assert evento.visitante  # huella del día, sin vínculo a la cuenta

    def test_listado_sin_criterios_no_es_busqueda(self, client, publicada):
        buscar(client)
        buscar(client, q="  ")
        buscar(client, orden="duracion")
        assert not EventoUso.objects.filter(tipo=BUSQUEDA).exists()

    def test_pasar_de_pagina_no_cuenta_de_nuevo(self, client, publicada):
        buscar(client, q="sistemas", page="2")
        assert not EventoUso.objects.filter(tipo=BUSQUEDA).exists()

    def test_bots_y_equipo_no_cuentan(
        self, client, publicada, administradora
    ):
        client.get(
            reverse("web:buscar"), {"q": "x"},
            HTTP_USER_AGENT="Googlebot/2.1",
        )
        client.force_login(administradora)
        buscar(client, q="sistemas")
        assert not EventoUso.objects.filter(tipo=BUSQUEDA).exists()
