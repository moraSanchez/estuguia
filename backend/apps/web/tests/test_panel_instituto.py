"""Panel institucional de solo lectura y exportación CSV (RF25, CU22)."""
import pytest

from django.urls import reverse

from apps.catalogo.models import Instituto
from apps.cuentas.models import Usuario
from apps.estadisticas.models import AccesoInstitucional, EventoUso
from apps.interacciones.models import Favorito

pytestmark = pytest.mark.django_db
URL = "web:panel_instituto"


@pytest.fixture
def lector(django_user_model, publicada):
    usuario = django_user_model.objects.create_user(
        email="difusion@instituto.example", password="clave-segura-123",
        nombre="Difusión", rol=Usuario.Rol.LECTOR_INSTITUCIONAL,
    )
    AccesoInstitucional.objects.create(
        usuario=usuario, instituto=publicada.instituto
    )
    return usuario


@pytest.fixture
def otro_instituto():
    return Instituto.objects.create(
        nombre="Otro Instituto", gestion=Instituto.Gestion.ESTATAL
    )


class AccesoTests:
    def test_visitante_va_al_login(self, client):
        respuesta = client.get(reverse(URL))
        assert respuesta.status_code == 302
        assert reverse("web:ingresar") in respuesta.url

    def test_estudiante_no_entra(self, client, estudiante):
        client.force_login(estudiante)
        assert client.get(reverse(URL)).url == reverse("web:inicio")
        assert client.get(
            reverse("web:panel_instituto_exportar")
        ).url == reverse("web:inicio")

    def test_lector_ve_su_instituto(self, client, lector, publicada):
        client.force_login(lector)
        respuesta = client.get(reverse(URL))
        assert respuesta.status_code == 200
        assert respuesta.context["reporte"].instituto == publicada.instituto
        assert "vista_previa" not in respuesta.context
        assert "Elegir otro instituto" not in respuesta.content.decode()
        html = respuesta.content.decode()
        assert "solo lectura" in html
        assert "chart.js@4.4.1" in html
        assert "calidad académica" not in html
        # La pestaña del panel aparece en la barra.
        assert "Panel instituto" in html

    def test_no_hay_rutas_por_instituto(self, client, lector, publicada,
                                        otro_instituto):
        # Ya no existe el panel elegido por id (vista previa del equipo).
        client.force_login(lector)
        for pk in (otro_instituto.pk, publicada.instituto.pk):
            for sufijo in ("", "exportar/", "consultas/"):
                assert client.get(
                    f"/panel/instituto/{pk}/{sufijo}"
                ).status_code == 404

    def test_acceso_inactivo(self, client, lector):
        AccesoInstitucional.objects.update(activo=False)
        client.force_login(lector)
        assert client.get(reverse(URL)).url == reverse("web:inicio")

    def test_solo_lectura(self, client, lector):
        client.force_login(lector)
        assert client.post(reverse(URL)).status_code == 405
        assert client.post(
            reverse("web:panel_instituto_exportar")
        ).status_code == 405

    def test_lector_no_entra_al_panel_del_equipo(self, client, lector):
        client.force_login(lector)
        assert client.get(reverse("web:panel")).url == reverse("web:inicio")
        assert client.get("/admin/").status_code == 302

    def test_lector_no_suma_vistas(self, client, lector, publicada):
        client.force_login(lector)
        client.get(
            reverse("web:ficha_carrera", args=[publicada.pk]),
            HTTP_USER_AGENT="Mozilla/5.0 Firefox/131.0",
        )
        assert not EventoUso.objects.exists()


class EquipoTests:
    """El equipo no entra al panel del instituto (sin vista previa)."""

    @pytest.mark.parametrize("nombre", [
        "web:panel_instituto", "web:panel_instituto_exportar",
        "web:panel_instituto_consultas",
    ])
    def test_administradora_va_a_su_panel(
        self, cliente_admin, publicada, nombre
    ):
        respuesta = cliente_admin.get(reverse(nombre))
        assert respuesta.status_code == 302
        assert respuesta.url == reverse("web:panel")

    def test_no_ve_selector_ni_datos(self, cliente_admin, publicada):
        respuesta = cliente_admin.get(reverse(URL), follow=True)
        html = respuesta.content.decode()
        assert "Elegir otro instituto" not in html
        assert "Vista previa del equipo" not in html
        assert "institutos" not in respuesta.context
        assert "solo para las cuentas de los institutos" in html

    def test_panel_del_equipo_sin_pestana_institutos(self, cliente_admin):
        html = cliente_admin.get(reverse("web:panel")).content.decode()
        assert f'href="{reverse(URL)}"' not in html


class ExportarTests:
    def test_csv_del_lector(self, client, lector, publicada):
        EventoUso.objects.create(
            tipo=EventoUso.Tipo.VISTA_CARRERA, carrera=publicada,
            instituto=publicada.instituto, visitante="v1",
        )
        client.force_login(lector)
        respuesta = client.get(
            reverse("web:panel_instituto_exportar"), {"periodo": "30"}
        )
        assert respuesta.status_code == 200
        assert respuesta["Content-Type"].startswith("text/csv")
        assert "attachment" in respuesta["Content-Disposition"]
        assert ".csv" in respuesta["Content-Disposition"]
        texto = respuesta.content.decode("utf-8-sig")
        assert texto.startswith("Reporte ESTUGUIA;")
        assert f"{publicada.nombre};1;0;0;" in texto
        # Sin datos personales.
        assert lector.email not in texto

    def test_el_equipo_no_exporta(self, cliente_admin, publicada):
        respuesta = cliente_admin.get(reverse("web:panel_instituto_exportar"))
        assert respuesta.status_code == 302
        assert "text/csv" not in respuesta.get("Content-Type", "")


def test_perfil_respeta_el_umbral(client, lector, publicada,
                                  django_user_model, settings):
    settings.ESTADISTICAS_UMBRAL_MINIMO = 2
    client.force_login(lector)
    html = client.get(reverse(URL)).content.decode()
    assert "Por ahora hay menos" not in html
    assert 'id="grafico-edad"' not in html

    for i in range(2):
        usuario = django_user_model.objects.create_user(
            email=f"i{i}@example.com", password="clave-segura-123",
            nombre=f"I {i}", rango_etario="21-24",
        )
        EventoUso.objects.create(
            tipo=EventoUso.Tipo.FAVORITO, carrera=publicada,
            instituto=publicada.instituto, usuario=usuario,
            visitante=f"u{i}",
        )
    respuesta = client.get(reverse(URL))
    assert respuesta.context["reporte"].perfil["edad"] == [
        ("21 a 24 años", 2)
    ]
    assert 'id="grafico-edad"' in respuesta.content.decode()


def test_login_del_lector_sin_cartel_de_bienvenida(client, lector):
    respuesta = client.post(
        reverse("web:ingresar"),
        {"email": lector.email, "password": "clave-segura-123"},
        follow=True,
    )
    assert respuesta.redirect_chain[-1][0] == reverse(URL)
    assert list(respuesta.context["messages"]) == []
    assert "Este es el panel de" not in respuesta.content.decode()


def test_textos_limpios_y_personas_en_favoritos(client, lector, publicada,
                                                django_user_model):
    for i in range(3):
        Favorito.objects.create(
            carrera=publicada,
            usuario=django_user_model.objects.create_user(
                email=f"f{i}@example.com", password="clave-segura-123",
                nombre=f"F {i}",
            ),
        )
    client.force_login(lector)
    respuesta = client.get(reverse(URL))
    html = respuesta.content.decode()
    assert respuesta.context["reporte"].personas_favoritos == 3
    assert "data-personas-favoritos>3<" in html
    assert "personas guardaron tu instituto en favoritos" in html
    assert "canal definido en el convenio" not in html
    assert "anonimizado" not in html
    assert "de otros institutos.</p>" in html
    assert "Por ahora hay menos" not in html
    assert "f0@example.com" not in html
