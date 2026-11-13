"""Fixtures de las pruebas de la API."""
import pytest
from rest_framework.test import APIClient

from django.core.cache import cache


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def api_logueada(api, estudiante):
    api.force_authenticate(user=estudiante)
    return api


@pytest.fixture(autouse=True)
def limpiar_limite_de_intentos():
    # El throttling guarda los intentos en la caché: se limpia entre
    # pruebas para que no se acumulen.
    cache.clear()
    yield
    cache.clear()
