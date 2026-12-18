"""Favoritos, solicitudes de información e indicadores de popularidad en
el sitio (RF09, RF10, RF13)."""
from datetime import date

import pytest

from django.urls import reverse

from apps.catalogo.models import Convenio
from apps.estadisticas.models import EventoUso
from apps.interacciones.models import Favorito, Lead

pytestmark = pytest.mark.django_db
Tipo = EventoUso.Tipo
NAVEGADOR = "Mozilla/5.0 (X11; Linux x86_64) Firefox/131.0"


@pytest.fixture
def usuarios(django_user_model):
    def crear(n):
        return [
            django_user_model.objects.create_user(
                email=f"persona{i}@example.com", password="clave-segura-123",
                nombre=f"Persona {i}", declara_mayor_18=True,
            )
            for i in range(n)
        ]
    return crear


@pytest.fixture
def convenio(publicada):
    return Convenio.objects.create(
        instituto=publicada.instituto, tipo=Convenio.Tipo.CAPTACION,
        email_contacto="difusion@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )


def ficha(client, carrera):
    return client.get(
        reverse("web:ficha_carrera", args=[carrera.pk]),
        HTTP_USER_AGENT=NAVEGADOR,
    )


# ---------------------------------------------------------------------
# Vistas de fichas
# ---------------------------------------------------------------------
class VistasTests:
    def test_ficha_de_carrera_registra_una_vista_por_dia(
        self, client, publicada, estudiante
    ):
        client.force_login(estudiante)
        ficha(client, publicada)
        ficha(client, publicada)
        evento = EventoUso.objects.get()
        assert evento.tipo == Tipo.VISTA_CARRERA
        assert evento.usuario == estudiante

    def test_ficha_de_instituto_registra_vista(self, client, publicada):
        url = reverse("web:ficha_instituto", args=[publicada.instituto.pk])
        client.get(url, HTTP_USER_AGENT=NAVEGADOR)
        client.get(url, HTTP_USER_AGENT=NAVEGADOR)
        assert EventoUso.objects.get().tipo == Tipo.VISTA_INSTITUTO

    def test_bot_no_registra(self, client, publicada):
        client.get(
            reverse("web:ficha_carrera", args=[publicada.pk]),
            HTTP_USER_AGENT="Googlebot/2.1",
        )
        assert not EventoUso.objects.exists()


# ---------------------------------------------------------------------
# Indicador de interés y umbral de privacidad
# ---------------------------------------------------------------------
class IndicadorInteresTests:
    def test_oculta_la_cifra_bajo_el_umbral(
        self, client, publicada, usuarios, settings
    ):
        settings.ESTADISTICAS_UMBRAL_MINIMO = 3
        for usuario in usuarios(2):
            Favorito.objects.create(usuario=usuario, carrera=publicada)

        html = ficha(client, publicada).content.decode()

        assert "estudiantes guardaron esta carrera" not in html
        assert "Todavía no hay suficientes datos" in html
        assert "calidad académica" not in html
        assert "Interés en esta carrera" in html
        assert "Interés en ESTUGUIA" not in html

    def test_muestra_la_cifra_desde_el_umbral(
        self, client, publicada, usuarios, settings
    ):
        settings.ESTADISTICAS_UMBRAL_MINIMO = 3
        for usuario in usuarios(3):
            Favorito.objects.create(usuario=usuario, carrera=publicada)

        respuesta = ficha(client, publicada)

        assert respuesta.context["interesados"] == 3
        html = respuesta.content.decode()
        assert "3 estudiantes guardaron esta carrera" in html
        assert "calidad académica" not in html
        # También es la más guardada de la semana.
        assert "Más guardada esta semana" in html

    def test_ficha_de_instituto_con_aviso(self, client, publicada):
        html = client.get(
            reverse("web:ficha_instituto", args=[publicada.instituto.pk])
        ).content.decode()
        assert "calidad académica" not in html
        assert "Interés en este instituto" in html
        assert "Interés en ESTUGUIA" not in html

    def test_ficha_de_instituto_muestra_el_total_sin_umbral(
        self, client, publicada, usuarios, settings
    ):
        settings.ESTADISTICAS_UMBRAL_MINIMO = 10
        url = reverse("web:ficha_instituto", args=[publicada.instituto.pk])
        html = client.get(url).content.decode()
        assert "0 estudiantes guardaron carreras de este instituto" in html
        assert "Todavía no hay suficientes datos" not in html

        for usuario in usuarios(2):
            Favorito.objects.create(usuario=usuario, carrera=publicada)
        respuesta = client.get(url)
        html = respuesta.content.decode()
        assert respuesta.context["interesados"] == 2
        assert "2 estudiantes guardaron carreras de este instituto" in html
        assert "Todavía no hay suficientes datos" not in html
        assert "@example.com" not in html


# ---------------------------------------------------------------------
# Favoritos
# ---------------------------------------------------------------------
class FavoritosTests:
    def test_requiere_sesion(self, client, publicada):
        respuesta = client.post(
            reverse("web:alternar_favorito", args=[publicada.pk])
        )
        assert respuesta.status_code == 302
        assert reverse("web:ingresar") in respuesta.url
        assert not Favorito.objects.exists()

    def test_guardar_y_quitar(self, client, publicada, estudiante):
        client.force_login(estudiante)
        url = reverse("web:alternar_favorito", args=[publicada.pk])

        client.post(url)
        assert Favorito.objects.filter(
            usuario=estudiante, carrera=publicada
        ).exists()
        assert EventoUso.objects.get().tipo == Tipo.FAVORITO
        assert ficha(client, publicada).context["es_favorita"]

        client.post(url)
        assert not Favorito.objects.exists()
        # Volver a guardarla el mismo día no infla el indicador.
        client.post(url)
        assert EventoUso.objects.filter(tipo=Tipo.FAVORITO).count() == 1

    def test_solo_post(self, client, publicada, estudiante):
        client.force_login(estudiante)
        respuesta = client.get(
            reverse("web:alternar_favorito", args=[publicada.pk])
        )
        assert respuesta.status_code == 405

    def test_mis_favoritos(self, client, publicada, estudiante):
        assert client.get(reverse("web:mis_favoritos")).status_code == 302
        client.force_login(estudiante)
        Favorito.objects.create(usuario=estudiante, carrera=publicada)
        respuesta = client.get(reverse("web:mis_favoritos"))
        assert respuesta.status_code == 200
        assert publicada.nombre in respuesta.content.decode()


# ---------------------------------------------------------------------
# Solicitudes de información (leads)
# ---------------------------------------------------------------------
class SolicitudesTests:
    def _solicitar(self, client, carrera, consentimiento=True):
        datos = {"consentimiento": "1"} if consentimiento else {}
        return client.post(
            reverse("web:solicitar_informacion", args=[carrera.pk]), datos
        )

    def test_sin_convenio_no_se_puede(self, client, publicada, estudiante):
        client.force_login(estudiante)
        assert "Solicitar información" not in ficha(
            client, publicada
        ).content.decode()
        self._solicitar(client, publicada)
        assert not Lead.objects.exists()

    def test_requiere_consentimiento(
        self, client, publicada, estudiante, convenio
    ):
        client.force_login(estudiante)
        self._solicitar(client, publicada, consentimiento=False)
        assert not Lead.objects.exists()

    def test_crea_lead_y_evento(self, client, publicada, estudiante, convenio):
        client.force_login(estudiante)
        assert "Solicitar información" in ficha(
            client, publicada
        ).content.decode()

        self._solicitar(client, publicada)
        self._solicitar(client, publicada)  # no duplica

        lead = Lead.objects.get()
        assert lead.usuario == estudiante
        # Se envía al contacto del convenio en el momento (CU15).
        assert lead.estado == Lead.Estado.ENVIADO
        assert EventoUso.objects.filter(
            tipo=Tipo.SOLICITUD_INFORMACION
        ).count() == 1
        assert ficha(client, publicada).context["lead_activo"] == lead

    def test_convenio_de_informacion_no_recibe_leads(
        self, client, publicada, estudiante, convenio
    ):
        convenio.tipo = Convenio.Tipo.INFORMACION
        convenio.save()
        client.force_login(estudiante)
        self._solicitar(client, publicada)
        assert not Lead.objects.exists()

    def test_revocar(self, client, publicada, estudiante, convenio,
                     usuarios):
        client.force_login(estudiante)
        self._solicitar(client, publicada)
        lead = Lead.objects.get()

        # Otra persona no puede revocarlo.
        otra = usuarios(1)[0]
        client.force_login(otra)
        url = reverse("web:revocar_solicitud", args=[lead.pk])
        assert client.post(url).status_code == 404

        client.force_login(estudiante)
        client.post(url)
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.REVOCADO
        assert lead.revocado_en is not None
        # Después puede volver a pedir información.
        self._solicitar(client, publicada)
        assert Lead.objects.filter(estado=Lead.Estado.ENVIADO).count() == 1


# ---------------------------------------------------------------------
# Buscador e inicio
# ---------------------------------------------------------------------
class BuscadorEInicioTests:
    def _guardada_por(self, carrera, usuarios):
        for usuario in usuarios:
            Favorito.objects.create(usuario=usuario, carrera=carrera)

    def test_insignia_en_el_buscador(
        self, client, publicada, usuarios, settings
    ):
        settings.ESTADISTICAS_UMBRAL_MINIMO = 2
        html = client.get(reverse("web:buscar")).content.decode()
        assert "Más guardada esta semana" not in html

        self._guardada_por(publicada, usuarios(2))
        html = client.get(reverse("web:buscar")).content.decode()
        assert "Más guardada esta semana" in html

    def test_tendencia_en_el_buscador(self, client, publicada, settings):
        settings.ESTADISTICAS_UMBRAL_MINIMO = 2
        EventoUso.objects.bulk_create([
            EventoUso(tipo=Tipo.VISTA_CARRERA, carrera=publicada,
                      instituto=publicada.instituto, visitante=f"v{i}")
            for i in range(2)
        ])
        respuesta = client.get(reverse("web:buscar"), {"provincia": "CABA"})
        assert respuesta.context["zona_tendencia"].nombre == "CABA"
        assert list(respuesta.context["en_tendencia"]) == [publicada]
        assert "En tendencia en CABA" in respuesta.content.decode()

    def test_secciones_del_inicio(self, client, publicada, usuarios,
                                  settings):
        settings.ESTADISTICAS_UMBRAL_MINIMO = 2
        html = client.get(reverse("web:inicio")).content.decode()
        assert 'id="popularidad"' not in html

        self._guardada_por(publicada, usuarios(2))
        respuesta = client.get(reverse("web:inicio"))
        assert respuesta.context["mas_guardadas"] == [publicada]
        html = respuesta.content.decode()
        assert 'id="popularidad"' in html
        assert "Más guardadas esta semana" in html
        assert "calidad académica" not in html


# ---------------------------------------------------------------------
# Perfil: rango etario opcional
# ---------------------------------------------------------------------
def test_perfil_guarda_rango_etario(client, estudiante):
    client.force_login(estudiante)
    respuesta = client.post(reverse("web:perfil"), {
        "nombre": "Luna Pérez", "nombre_visible": "", "localidad": "",
        "rango_etario": "21-24",
    })
    assert respuesta.status_code == 302
    estudiante.refresh_from_db()
    assert estudiante.rango_etario == "21-24"

    client.post(reverse("web:perfil"), {
        "nombre": "Luna Pérez", "nombre_visible": "", "localidad": "",
        "rango_etario": "",
    })
    estudiante.refresh_from_db()
    assert estudiante.rango_etario == ""
