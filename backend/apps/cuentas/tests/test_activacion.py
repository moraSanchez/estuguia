"""Activación de la cuenta por correo y vinculación con Google.

- Registro web con correo y contraseña: cuenta inactiva + correo con el
  enlace firmado; aviso al intentar ingresar sin activar; activación
  (GET valida, POST activa e inicia sesión); enlace vencido o inválido;
  reenvío con espera.
- Google (callback simulado): vincula la cuenta existente por correo y,
  si esperaba activación, la activa, sin cambiar el rol.
"""
import re
import time
from unittest import mock

import pytest

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.urls import reverse

from apps.cuentas import google, servicios

pytestmark = pytest.mark.django_db
Usuario = get_user_model()

REGISTRO = {
    "nombre": "Sol",
    "apellido": "Gómez",
    "email": "Sol@Example.com",
    "password": "una-clave-larga-2026",
    "declara_mayor_18": "on",
    "acepta_terminos": "on",
}
EMAIL = "sol@example.com"


@pytest.fixture(autouse=True)
def sin_esperas_previas():
    cache.clear()
    yield
    cache.clear()


def logueada(client):
    return "_auth_user_id" in client.session


def registrar(client):
    respuesta = client.post(reverse("web:registrarse"), REGISTRO)
    assert respuesta.status_code == 302
    return Usuario.objects.get(email=EMAIL)


def token_del_correo(correo):
    encontrado = re.search(r"/cuenta/activar/([^/\s]+)/", correo.body)
    assert encontrado, correo.body
    return encontrado.group(1)


def url_activar(token):
    return reverse("web:activar_cuenta", args=[token])


class RegistroPendienteTests:
    def test_crea_inactiva_y_manda_el_enlace(self, client):
        usuario = registrar(client)

        assert not usuario.is_active
        assert usuario.verificacion_pendiente
        assert usuario.rol == Usuario.Rol.ESTUDIANTE
        assert not logueada(client)
        assert len(mail.outbox) == 1
        correo = mail.outbox[0]
        assert correo.to == [EMAIL]
        assert "Activá tu cuenta" in correo.subject
        assert token_del_correo(correo)

    def test_pantalla_revisa_tu_correo(self, client):
        registrar(client)

        respuesta = client.get(reverse("web:activacion_enviada"))

        assert respuesta.status_code == 200
        html = respuesta.content.decode()
        assert "Revisá tu bandeja de entrada para activar tu cuenta" in html
        assert EMAIL in html
        assert reverse("web:reenviar_activacion") in html

    def test_login_sin_activar_explica_y_ofrece_reenvio(self, client):
        registrar(client)

        respuesta = client.post(
            reverse("web:ingresar"),
            {"email": REGISTRO["email"], "password": REGISTRO["password"]},
        )

        assert respuesta.status_code == 200
        assert respuesta.context["form"].cuenta_pendiente_email == EMAIL
        html = respuesta.content.decode()
        assert "Todavía no activaste tu cuenta" in html
        assert reverse("web:reenviar_activacion") in html
        assert not logueada(client)

    def test_login_sin_activar_con_clave_mala_no_revela_la_cuenta(
        self, client
    ):
        registrar(client)
        respuesta = client.post(
            reverse("web:ingresar"), {"email": EMAIL, "password": "otra"}
        )
        assert respuesta.context["form"].cuenta_pendiente_email == ""
        assert "Todavía no activaste" not in respuesta.content.decode()

    def test_registrarse_de_nuevo_ofrece_reenvio(self, client):
        registrar(client)
        respuesta = client.post(reverse("web:registrarse"), REGISTRO)
        assert respuesta.context["form"].cuenta_pendiente_email == EMAIL
        assert Usuario.objects.filter(email__iexact=EMAIL).count() == 1

    def test_cuentas_existentes_y_del_admin_siguen_activas(
        self, client, estudiante, administradora
    ):
        assert estudiante.is_active and not estudiante.verificacion_pendiente
        assert administradora.is_active
        respuesta = client.post(
            reverse("web:ingresar"),
            {"email": estudiante.email, "password": "clave-segura-123"},
        )
        assert respuesta.status_code == 302
        assert logueada(client)


    def test_si_el_correo_falla_no_hay_500_y_se_puede_reenviar(
        self, client
    ):
        with mock.patch(
            "apps.cuentas.servicios.send_mail",
            side_effect=OSError("SMTP caído"),
        ):
            respuesta = client.post(
                reverse("web:registrarse"), REGISTRO, follow=True
            )

        assert respuesta.status_code == 200
        assert respuesta.redirect_chain[-1][0] == reverse(
            "web:activacion_enviada"
        )
        assert "no pudimos mandarte el correo" in respuesta.content.decode()
        usuario = Usuario.objects.get(email=EMAIL)
        assert usuario.verificacion_pendiente and not usuario.is_active
        assert len(mail.outbox) == 0

        # Sin espera: el envío fallido no cuenta para el reenvío.
        client.post(reverse("web:reenviar_activacion"), {"email": EMAIL})
        assert len(mail.outbox) == 1
        assert token_del_correo(mail.outbox[0])


class ActivacionTests:
    def test_el_get_no_activa(self, client):
        usuario = registrar(client)
        token = token_del_correo(mail.outbox[0])

        respuesta = client.get(url_activar(token))

        assert respuesta.status_code == 200
        assert respuesta.context["estado"] == "confirmar"
        usuario.refresh_from_db()
        assert not usuario.is_active
        assert not logueada(client)

    def test_activa_inicia_sesion_y_va_al_perfil(self, client):
        usuario = registrar(client)
        token = token_del_correo(mail.outbox[0])

        respuesta = client.post(url_activar(token))

        assert respuesta.status_code == 302
        assert respuesta.url == reverse("web:perfil")
        usuario.refresh_from_db()
        assert usuario.is_active
        assert not usuario.verificacion_pendiente
        assert logueada(client)

    def test_enlace_usado_no_vuelve_a_iniciar_sesion(self, client):
        registrar(client)
        token = token_del_correo(mail.outbox[0])
        client.post(url_activar(token))
        client.logout()

        assert client.get(url_activar(token)).url == reverse("web:ingresar")
        respuesta = client.post(url_activar(token))
        assert respuesta.url == reverse("web:ingresar")
        assert not logueada(client)

    def test_enlace_vencido(self, client, settings):
        usuario = registrar(client)
        token = token_del_correo(mail.outbox[0])
        despues = time.time() + (settings.ACTIVACION_VALIDEZ_HORAS + 1) * 3600

        with mock.patch("django.core.signing.time.time", return_value=despues):
            respuesta = client.get(url_activar(token))
            post = client.post(url_activar(token))

        assert respuesta.status_code == 400
        assert respuesta.context["vencido"]
        # Se ofrece pedir otro con el correo ya cargado.
        assert respuesta.context["email"] == EMAIL
        assert "Pedir un enlace nuevo" in respuesta.content.decode()
        assert post.status_code == 400
        usuario.refresh_from_db()
        assert not usuario.is_active

    def test_enlace_adulterado(self, client):
        usuario = registrar(client)
        token = token_del_correo(mail.outbox[0])

        respuesta = client.post(url_activar(token[:-2] + "xx"))

        assert respuesta.status_code == 400
        assert not respuesta.context["vencido"]
        usuario.refresh_from_db()
        assert not usuario.is_active

    def test_cuenta_desactivada_por_el_equipo_no_se_reactiva(
        self, client, estudiante
    ):
        estudiante.is_active = False
        estudiante.save()
        token = servicios.token_activacion(estudiante)

        assert client.post(url_activar(token)).status_code == 400
        estudiante.refresh_from_db()
        assert not estudiante.is_active


class ReenvioTests:
    def test_reenvia_despues_de_la_espera(self, client):
        registrar(client)
        cache.clear()  # pasó la espera

        respuesta = client.post(
            reverse("web:reenviar_activacion"), {"email": EMAIL}
        )

        assert respuesta.url == reverse("web:activacion_enviada")
        assert len(mail.outbox) == 2
        # El enlace nuevo también activa.
        client.post(url_activar(token_del_correo(mail.outbox[1])))
        assert Usuario.objects.get(email=EMAIL).is_active

    def test_espera_entre_reenvios(self, client):
        registrar(client)

        client.post(reverse("web:reenviar_activacion"), {"email": EMAIL})

        assert len(mail.outbox) == 1  # solo el del registro

    def test_tope_por_hora(self, client, settings):
        settings.ACTIVACION_REENVIO_SEGUNDOS = 0
        settings.ACTIVACION_REENVIOS_POR_HORA = 3
        registrar(client)  # cuenta como el primero

        for _ in range(4):
            client.post(reverse("web:reenviar_activacion"), {"email": EMAIL})

        assert len(mail.outbox) == 3

    def test_correo_sin_cuenta_no_se_revela(self, client):
        respuesta = client.post(
            reverse("web:reenviar_activacion"),
            {"email": "nadie@example.com"},
            follow=True,
        )
        assert mail.outbox == []
        assert "Si hay una cuenta pendiente" in respuesta.content.decode()

    def test_no_reenvia_a_cuentas_activas(self, client, estudiante):
        client.post(
            reverse("web:reenviar_activacion"), {"email": estudiante.email}
        )
        assert mail.outbox == []


# ---------------------------------------------------------------------
# Google (callback simulado)
# ---------------------------------------------------------------------
def post_google(client):
    client.cookies["g_csrf_token"] = "abc"
    return client.post(
        reverse("web:ingresar_google"),
        {"credential": "token", "g_csrf_token": "abc"},
    )


def identidad(email, sub="google-777", nombre="Sol Gómez"):
    return google.IdentidadGoogle(sub=sub, email=email, nombre=nombre)


class GoogleTests:
    def test_activa_y_vincula_una_cuenta_pendiente(self, client):
        registrar(client)
        with mock.patch(
            "apps.cuentas.google.verificar_id_token",
            return_value=identidad(EMAIL),
        ):
            respuesta = post_google(client)

        assert respuesta.status_code == 302
        assert logueada(client)
        assert Usuario.objects.filter(email__iexact=EMAIL).count() == 1
        usuario = Usuario.objects.get(email=EMAIL)
        assert usuario.is_active and not usuario.verificacion_pendiente
        assert usuario.google_sub == "google-777"
        assert usuario.rol == Usuario.Rol.ESTUDIANTE

    def test_vincula_sin_cambiar_el_rol(self, client, django_user_model):
        lector = django_user_model.objects.create_user(
            email="Difusion@Instituto.example", password="clave-segura-123",
            nombre="Difusión", rol=Usuario.Rol.LECTOR_INSTITUCIONAL,
        )
        with mock.patch(
            "apps.cuentas.google.verificar_id_token",
            return_value=identidad("difusion@instituto.example"),
        ):
            post_google(client)

        lector.refresh_from_db()
        assert lector.rol == Usuario.Rol.LECTOR_INSTITUCIONAL
        assert lector.google_sub == "google-777"
        assert django_user_model.objects.count() == 1
        assert logueada(client)

    def test_cuenta_desactivada_por_el_equipo_no_entra(
        self, client, estudiante
    ):
        estudiante.is_active = False
        estudiante.save()
        with mock.patch(
            "apps.cuentas.google.verificar_id_token",
            return_value=identidad(estudiante.email.lower()),
        ):
            respuesta = post_google(client)

        assert respuesta.url == reverse("web:ingresar")
        assert not logueada(client)
        estudiante.refresh_from_db()
        assert not estudiante.is_active

    def test_cuenta_nueva_es_estudiante_activa_con_nombre_de_google(
        self, client
    ):
        with mock.patch(
            "apps.cuentas.google.verificar_id_token",
            return_value=identidad("nueva@gmail.com", nombre="Ana Pérez"),
        ):
            post_google(client)
        client.post(
            reverse("web:registrarse_google"),
            {"declara_mayor_18": "on", "acepta_terminos": "on"},
        )

        usuario = Usuario.objects.get(email="nueva@gmail.com")
        assert usuario.nombre == "Ana Pérez"
        assert usuario.rol == Usuario.Rol.ESTUDIANTE
        assert usuario.is_active and not usuario.verificacion_pendiente
        assert not usuario.has_usable_password()
        assert mail.outbox == []  # Google ya verificó el correo

    def test_boton_en_login_y_registro(self, client, settings):
        settings.GOOGLE_OAUTH_CLIENT_ID = "web.apps.googleusercontent.com"
        for nombre in ("web:ingresar", "web:registrarse"):
            html = client.get(reverse(nombre)).content.decode()
            assert "data-boton-google" in html
            assert "Continuar con Google" in html
            assert "o continuá con Google" in html

    def test_sin_client_id_no_hay_boton(self, client, settings):
        settings.GOOGLE_OAUTH_CLIENT_ID = ""
        settings.GOOGLE_OAUTH_WEB_CLIENT_ID = ""
        for nombre in ("web:ingresar", "web:registrarse"):
            html = client.get(reverse(nombre)).content.decode()
            assert "data-boton-google" not in html
            assert "o continuá con Google" not in html
