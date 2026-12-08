"""«Continuar con Google» en el sitio: OAuth 2.0 con redirección.

Google se simula: el canje del código (requests.post) y la verificación
del ID token. Las pruebas no salen a la red.
"""
from unittest import mock
from urllib.parse import parse_qs, urlparse

import pytest

from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.cuentas import google

pytestmark = pytest.mark.django_db
Usuario = get_user_model()

CLIENT_ID = "web.apps.googleusercontent.com"
IDENTIDAD = google.IdentidadGoogle(
    sub="google-555", email="sol@gmail.com", nombre="Sol Gómez"
)


@pytest.fixture
def configurado(settings):
    settings.GOOGLE_OAUTH_CLIENT_ID = CLIENT_ID
    settings.GOOGLE_OAUTH_CLIENT_SECRET = "secreto-de-prueba"
    settings.GOOGLE_OAUTH_REDIRECT_URI = ""
    settings.ALLOWED_HOSTS = ["testserver", "127.0.0.1", "localhost"]
    return settings


def logueada(client):
    return "_auth_user_id" in client.session


def iniciar(client, **extra):
    respuesta = client.get(reverse("web:google_iniciar"), **extra)
    assert respuesta.status_code == 302
    return respuesta, parse_qs(urlparse(respuesta.url).query)


def respuesta_token(status=200, datos=None):
    respuesta = mock.Mock(status_code=status)
    respuesta.json.return_value = (
        {"id_token": "id-token"} if datos is None else datos
    )
    return respuesta


def volver(client, state, **parametros):
    return client.get(
        reverse("web:google_callback"),
        {"state": state, "code": "codigo", **parametros},
    )


class BotonTests:
    @pytest.mark.parametrize("nombre", ["web:ingresar", "web:registrarse"])
    def test_boton_propio_sin_script_de_google(
        self, client, configurado, nombre
    ):
        html = client.get(reverse(nombre)).content.decode()

        assert 'class="boton-google"' in html
        assert reverse("web:google_iniciar") in html
        assert "Continuar con Google" in html
        # Sin el iframe de Google Identity Services.
        assert "accounts.google.com/gsi/client" not in html
        assert "g_id_onload" not in html

    def test_se_ve_tambien_por_127_0_0_1(self, client, configurado):
        html = client.get(
            reverse("web:ingresar"), HTTP_HOST="127.0.0.1:8000"
        ).content.decode()
        assert 'class="boton-google"' in html

    def test_login_conserva_el_next(self, client, configurado):
        html = client.get(
            reverse("web:ingresar"), {"next": "/perfil/"}
        ).content.decode()
        assert f'{reverse("web:google_iniciar")}?next=/perfil/' in html


class IniciarTests:
    def test_manda_a_google_con_state_y_nonce(self, client, configurado):
        respuesta, parametros = iniciar(client)

        assert respuesta.url.startswith(google.URL_AUTORIZACION)
        assert parametros["client_id"] == [CLIENT_ID]
        assert parametros["response_type"] == ["code"]
        assert parametros["scope"] == ["openid email profile"]
        assert parametros["redirect_uri"] == [
            "http://testserver/accounts/google/login/callback/"
        ]
        sesion = client.session["google_oauth"]
        assert parametros["state"] == [sesion["state"]]
        assert parametros["nonce"] == [sesion["nonce"]]

    @pytest.mark.parametrize("host", ["127.0.0.1:8000", "localhost:8000"])
    def test_vuelve_al_mismo_dominio(self, client, configurado, host):
        _, parametros = iniciar(client, HTTP_HOST=host)
        assert parametros["redirect_uri"] == [
            f"http://{host}/accounts/google/login/callback/"
        ]

    def test_redirect_uri_fija(self, client, configurado):
        configurado.GOOGLE_OAUTH_REDIRECT_URI = (
            "https://estuguia.example/accounts/google/login/callback/"
        )
        _, parametros = iniciar(client)
        assert parametros["redirect_uri"] == [
            configurado.GOOGLE_OAUTH_REDIRECT_URI
        ]

    def test_sin_secret_avisa_y_no_sale_a_google(self, client, configurado):
        configurado.GOOGLE_OAUTH_CLIENT_SECRET = ""
        respuesta = client.get(reverse("web:google_iniciar"), follow=True)

        assert respuesta.redirect_chain[0][0] == reverse("web:ingresar")
        assert "accounts.google.com" not in respuesta.redirect_chain[0][0]
        assert "google_oauth" not in client.session

    def test_next_externo_se_descarta(self, client, configurado):
        iniciar(client, data={"next": "https://malicioso.example/"})
        assert client.session["google_oauth"]["next"] == ""


class CallbackTests:
    @mock.patch(
        "apps.cuentas.google.verificar_id_token", return_value=IDENTIDAD
    )
    @mock.patch("apps.cuentas.google.requests.post")
    def test_cuenta_existente_entra(
        self, post, verificar, client, configurado
    ):
        Usuario.objects.create_user(
            email="Sol@Gmail.com", nombre="Sol", password="clave-segura-123"
        )
        post.return_value = respuesta_token()
        _, parametros = iniciar(client)
        nonce = client.session["google_oauth"]["nonce"]

        respuesta = volver(client, parametros["state"][0])

        assert respuesta.status_code == 302
        assert respuesta.url == reverse("web:buscar")
        assert logueada(client)
        # Canje del código con el secret y la misma redirect_uri.
        enviado = post.call_args.kwargs["data"]
        assert enviado["client_secret"] == "secreto-de-prueba"
        assert enviado["code"] == "codigo"
        assert enviado["redirect_uri"] == parametros["redirect_uri"][0]
        verificar.assert_called_once_with("id-token", nonce=nonce)
        usuario = Usuario.objects.get()
        assert usuario.google_sub == "google-555"

    @mock.patch(
        "apps.cuentas.google.verificar_id_token", return_value=IDENTIDAD
    )
    @mock.patch(
        "apps.cuentas.google.requests.post", return_value=respuesta_token()
    )
    def test_respeta_el_next(self, post, verificar, client, configurado):
        Usuario.objects.create_user(email="sol@gmail.com", nombre="Sol")
        _, parametros = iniciar(client, data={"next": "/perfil/"})

        respuesta = volver(client, parametros["state"][0])

        assert respuesta.url == "/perfil/"

    @mock.patch(
        "apps.cuentas.google.verificar_id_token", return_value=IDENTIDAD
    )
    @mock.patch(
        "apps.cuentas.google.requests.post", return_value=respuesta_token()
    )
    def test_cuenta_nueva_pide_declaraciones(
        self, post, verificar, client, configurado
    ):
        _, parametros = iniciar(client)

        respuesta = volver(client, parametros["state"][0])

        assert respuesta.url == reverse("web:registrarse_google")
        assert not Usuario.objects.exists()
        client.post(
            reverse("web:registrarse_google"),
            {"declara_mayor_18": "on", "acepta_terminos": "on"},
        )
        usuario = Usuario.objects.get(email="sol@gmail.com")
        assert usuario.rol == Usuario.Rol.ESTUDIANTE
        assert usuario.is_active
        assert logueada(client)

    @mock.patch(
        "apps.cuentas.google.verificar_id_token", return_value=IDENTIDAD
    )
    @mock.patch(
        "apps.cuentas.google.requests.post", return_value=respuesta_token()
    )
    def test_state_distinto_se_rechaza(
        self, post, verificar, client, configurado
    ):
        iniciar(client)

        respuesta = volver(client, "otro-state")

        assert respuesta.url == reverse("web:ingresar")
        post.assert_not_called()
        assert not logueada(client)

    @mock.patch(
        "apps.cuentas.google.verificar_id_token", return_value=IDENTIDAD
    )
    @mock.patch(
        "apps.cuentas.google.requests.post", return_value=respuesta_token()
    )
    def test_state_de_un_solo_uso(self, post, verificar, client, configurado):
        Usuario.objects.create_user(email="sol@gmail.com", nombre="Sol")
        _, parametros = iniciar(client)
        state = parametros["state"][0]
        volver(client, state)
        client.logout()

        respuesta = volver(client, state)

        assert respuesta.url == reverse("web:ingresar")
        assert post.call_count == 1
        assert not logueada(client)

    def test_sin_inicio_previo(self, client, configurado):
        respuesta = volver(client, "cualquiera")
        assert respuesta.url == reverse("web:ingresar")

    def test_la_persona_cancela(self, client, configurado):
        _, parametros = iniciar(client)
        respuesta = client.get(
            reverse("web:google_callback"),
            {"state": parametros["state"][0], "error": "access_denied"},
        )
        assert respuesta.url == reverse("web:ingresar")
        assert not logueada(client)

    @mock.patch(
        "apps.cuentas.google.requests.post",
        return_value=respuesta_token(400, {"error": "invalid_grant"}),
    )
    def test_google_rechaza_el_codigo(self, post, client, configurado):
        _, parametros = iniciar(client)
        respuesta = volver(client, parametros["state"][0])
        assert respuesta.url == reverse("web:ingresar")
        assert not logueada(client)

    @mock.patch(
        "apps.cuentas.google.verificar_id_token",
        side_effect=google.TokenGoogleInvalido("El token no es válido."),
    )
    @mock.patch(
        "apps.cuentas.google.requests.post", return_value=respuesta_token()
    )
    def test_token_invalido_o_nonce_distinto(
        self, post, verificar, client, configurado
    ):
        _, parametros = iniciar(client)
        respuesta = volver(client, parametros["state"][0])
        assert respuesta.url == reverse("web:ingresar")
        assert not logueada(client)


class NonceTests:
    def _datos(self, nonce):
        return {
            "sub": "1", "email": "a@gmail.com", "email_verified": True,
            "name": "A", "nonce": nonce,
        }

    def test_nonce_correcto(self, settings):
        settings.GOOGLE_OAUTH_CLIENT_IDS = [CLIENT_ID]
        with mock.patch(
            "apps.cuentas.google.id_token.verify_oauth2_token",
            return_value=self._datos("n1"),
        ):
            assert google.verificar_id_token("t", nonce="n1").email == (
                "a@gmail.com"
            )

    def test_nonce_distinto(self, settings):
        settings.GOOGLE_OAUTH_CLIENT_IDS = [CLIENT_ID]
        with mock.patch(
            "apps.cuentas.google.id_token.verify_oauth2_token",
            return_value=self._datos("otro"),
        ), pytest.raises(google.TokenGoogleInvalido):
            google.verificar_id_token("t", nonce="n1")
