"""Validación de correos reales en el registro (web y API).

El DNS se simula: las pruebas no salen a la red.
"""
import dns.exception
import dns.resolver
import pytest

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.cuentas import correo

pytestmark = pytest.mark.django_db
Usuario = get_user_model()

REGISTRO = {
    "nombre": "Sol",
    "apellido": "Gómez",
    "email": "sol@dominio-real.com.ar",
    "password": "una-clave-larga-2026",
    "declara_mayor_18": "on",
    "acepta_terminos": "on",
}


def simular_dns(monkeypatch, respuestas):
    """``respuestas``: {"MX": valor o excepción, "A": ...}."""

    def resolve(self, dominio, tipo):
        resultado = respuestas.get(tipo, dns.resolver.NoAnswer())
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    monkeypatch.setattr(dns.resolver.Resolver, "resolve", resolve)


@pytest.fixture
def con_dns(settings):
    settings.CORREO_VERIFICAR_DNS = True
    return settings


def codigo_de(email):
    with pytest.raises(ValidationError) as error:
        correo.validar_correo_real(email)
    return error.value.code


class SintaxisYDescartablesTests:
    @pytest.mark.parametrize(
        "email", ["", "sin-arroba", "dos@@dominio.com", "a@b", "x@.com"]
    )
    def test_rechaza_sintaxis_invalida(self, email):
        assert codigo_de(email) == "sintaxis"

    @pytest.mark.parametrize("email", [
        "a@mailinator.com", "a@tempmail.com", "a@guerrillamail.com",
        "a@yopmail.com", "a@10minutemail.com", "a@MAILINATOR.COM",
        "a@sub.mailinator.com",
    ])
    def test_rechaza_descartables(self, email):
        assert codigo_de(email) == "descartable"

    def test_no_confunde_dominios_parecidos(self, settings):
        settings.CORREO_VERIFICAR_DNS = False
        correo.validar_correo_real("a@notmailinator.com")
        correo.validar_correo_real("a@gmail.com")


class DnsTests:
    def test_dominio_con_mx(self, con_dns, monkeypatch):
        simular_dns(monkeypatch, {"MX": ["mx1"]})
        correo.validar_correo_real("a@dominio-real.com.ar")

    def test_sin_mx_pero_con_a(self, con_dns, monkeypatch):
        simular_dns(monkeypatch, {"A": ["1.2.3.4"]})
        correo.validar_correo_real("a@dominio-real.com.ar")

    def test_dominio_inexistente(self, con_dns, monkeypatch):
        simular_dns(monkeypatch, {
            "MX": dns.resolver.NXDOMAIN(), "A": dns.resolver.NXDOMAIN(),
        })
        assert codigo_de("a@no-existe-123.com") == "sin_mx"

    def test_sin_mx_ni_a(self, con_dns, monkeypatch):
        simular_dns(monkeypatch, {})
        assert codigo_de("a@dominio-vacio.com") == "sin_mx"

    @pytest.mark.parametrize("falla", [
        dns.exception.Timeout(), dns.resolver.NoNameservers(), OSError(),
    ])
    def test_sin_red_no_bloquea(self, con_dns, monkeypatch, falla):
        simular_dns(monkeypatch, {"MX": falla, "A": falla})
        correo.validar_correo_real("a@dominio-real.com.ar")

    def test_desactivado_no_consulta(self, settings, monkeypatch):
        settings.CORREO_VERIFICAR_DNS = False

        def explota(*args, **kwargs):
            raise AssertionError("no debería consultar el DNS")

        monkeypatch.setattr(dns.resolver.Resolver, "resolve", explota)
        correo.validar_correo_real("a@dominio-real.com.ar")


class RegistroConCorreoRealTests:
    def test_web_rechaza_descartable(self, client):
        respuesta = client.post(
            reverse("web:registrarse"),
            {**REGISTRO, "email": "sol@yopmail.com"},
        )
        assert respuesta.status_code == 200
        assert "email" in respuesta.context["form"].errors
        assert not Usuario.objects.exists()

    def test_web_rechaza_dominio_sin_mx(self, client, con_dns, monkeypatch):
        simular_dns(monkeypatch, {"MX": dns.resolver.NXDOMAIN()})
        respuesta = client.post(reverse("web:registrarse"), REGISTRO)
        errores = respuesta.context["form"].errors["email"]
        assert correo.ERROR_DOMINIO in errores
        assert not Usuario.objects.exists()

    def test_web_acepta_dominio_con_mx(self, client, con_dns, monkeypatch):
        simular_dns(monkeypatch, {"MX": ["mx1"]})
        respuesta = client.post(reverse("web:registrarse"), REGISTRO)
        assert respuesta.status_code == 302
        assert Usuario.objects.filter(email=REGISTRO["email"]).exists()

    def test_api_rechaza_descartable(self, client):
        respuesta = client.post(
            reverse("api:autenticacion:registro"),
            {
                "email": "sol@mailinator.com",
                "nombre": "Sol",
                "password": "una-clave-larga-2026",
                "declara_mayor_18": True,
                "acepta_terminos": True,
            },
            content_type="application/json",
        )
        assert respuesta.status_code == 400
        assert "email" in respuesta.json()
        assert not Usuario.objects.exists()
