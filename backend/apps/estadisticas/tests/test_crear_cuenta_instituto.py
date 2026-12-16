"""Comando crear_cuenta_instituto y datos de ejemplo del panel."""
from io import StringIO

import pytest

from django.core.management import CommandError, call_command
from django.urls import reverse

from apps.catalogo.models import Convenio, Instituto
from apps.cuentas.models import Usuario
from apps.estadisticas import cuentas_institucionales as cuentas
from apps.estadisticas import datos_demo, reporte
from apps.estadisticas.models import AccesoInstitucional, EventoUso
from apps.interacciones.models import Favorito, Lead

pytestmark = pytest.mark.django_db
EMAIL = "escuela.davinci@estuguia.com.ar"


@pytest.fixture
def da_vinci(publicada):
    instituto = publicada.instituto
    instituto.nombre = "Leonardo Da Vinci Esc. Sup. de Arte Multimedial"
    instituto.save()
    return instituto


def correr(*args):
    salida = StringIO()
    call_command("crear_cuenta_instituto", *args, stdout=salida)
    return salida.getvalue()


class BusquedaTests:
    def test_encuentra_con_abreviaturas(self, da_vinci):
        Instituto.objects.create(
            nombre="Colegio Leonardo Da Vinci",
            gestion=Instituto.Gestion.PRIVADA,
        )
        assert cuentas.buscar_instituto("Escuela Da Vinci") == da_vinci

    def test_ambiguo_o_inexistente(self, da_vinci):
        Instituto.objects.create(
            nombre="Escuela Superior Da Vinci",
            gestion=Instituto.Gestion.PRIVADA,
        )
        with pytest.raises(cuentas.ErrorCuenta, match="varios"):
            cuentas.buscar_instituto("Escuela Da Vinci")
        with pytest.raises(cuentas.ErrorCuenta, match="No encontré"):
            cuentas.buscar_instituto("Instituto Inexistente")

    @pytest.mark.parametrize("nombre, correo", [
        ("Escuela Da Vinci", EMAIL),
        ("Instituto Superior N° 30", "instituto.superiorn30@estuguia.com.ar"),
        ("Técnica", "tecnica@estuguia.com.ar"),
    ])
    def test_correo(self, nombre, correo):
        assert cuentas.correo_para(nombre) == correo


class ComandoTests:
    def test_crea_cuenta_convenio_acceso_y_datos(self, da_vinci):
        salida = correr()

        usuario = Usuario.objects.get(email=EMAIL)
        assert usuario.rol == Usuario.Rol.LECTOR_INSTITUCIONAL
        assert not usuario.is_staff and not usuario.is_superuser
        assert usuario.check_password("DemoInstituto2026")
        acceso = AccesoInstitucional.objects.get(usuario=usuario)
        assert acceso.instituto == da_vinci and acceso.activo
        convenio = Convenio.objects.get(instituto=da_vinci)
        assert convenio.estado == Convenio.Estado.VIGENTE
        assert convenio.tipo in Convenio.TIPOS_CON_LEADS
        assert acceso.convenio == convenio
        da_vinci.refresh_from_db()
        assert da_vinci.convenio_activo

        assert f"Correo:      {EMAIL}" in salida
        assert "Contraseña:  DemoInstituto2026" in salida
        assert f"(id {da_vinci.pk})" in salida

        # Las visitas de ejemplo llenan el panel.
        r = reporte.reporte_institucional(da_vinci)
        assert r.totales["vistas_carreras"] > 0
        assert r.carreras[0].vistas > 0

    def test_es_idempotente(self, da_vinci):
        correr()
        eventos = EventoUso.objects.count()
        salida = correr("--password", "OtraClave2026")
        assert "actualizada" in salida
        assert "ya estaban cargados" in salida
        assert EventoUso.objects.count() == eventos
        assert Usuario.objects.filter(email=EMAIL).count() == 1
        assert Convenio.objects.filter(instituto=da_vinci).count() == 1
        assert Usuario.objects.get(email=EMAIL).check_password(
            "OtraClave2026"
        )

    def test_no_carga_demo_si_hay_actividad_real(self, da_vinci, publicada):
        EventoUso.objects.create(
            tipo=EventoUso.Tipo.VISTA_CARRERA, carrera=publicada,
            instituto=da_vinci, visitante="real",
        )
        salida = correr()
        assert "ya tiene actividad real" in salida
        assert EventoUso.objects.count() == 1

    def test_opciones_explicitas(self, da_vinci):
        correr("--instituto-id", str(da_vinci.pk), "--email",
               "difusion@estuguia.com.ar", "--sin-datos-demo")
        assert Usuario.objects.filter(
            email="difusion@estuguia.com.ar"
        ).exists()
        assert not EventoUso.objects.exists()

    def test_no_pisa_otras_cuentas(self, da_vinci, django_user_model):
        django_user_model.objects.create_user(
            email=EMAIL, password="x", nombre="Estudiante"
        )
        with pytest.raises(CommandError, match="no es una cuenta"):
            correr()

    def test_quitar_datos_demo(self, da_vinci):
        correr()
        # Cuenta ficticia con su consulta, de una versión anterior.
        vieja = Usuario.objects.create_user(
            email=f"estudiante01@{datos_demo.DOMINIO_DEMO}", password=None,
            nombre="Estudiante demo 01",
        )
        carrera = da_vinci.carreras.first()
        Favorito.objects.create(usuario=vieja, carrera=carrera)
        Lead.objects.create(usuario=vieja, carrera=carrera)
        salida = correr("--quitar-datos-demo")
        assert "Se borraron" in salida
        assert not EventoUso.objects.exists()
        assert not Favorito.objects.exists() and not Lead.objects.exists()
        assert not Usuario.objects.filter(
            email__endswith=f"@{datos_demo.DOMINIO_DEMO}"
        ).exists()
        # La cuenta institucional sigue.
        assert Usuario.objects.filter(email=EMAIL).exists()

    def test_no_crea_usuarios_ni_consultas_demo(self, da_vinci):
        correr()
        assert EventoUso.objects.exists()
        assert not EventoUso.objects.filter(usuario__isnull=False).exists()
        assert not Usuario.objects.exclude(email=EMAIL).exists()
        assert not Favorito.objects.exists() and not Lead.objects.exists()


def test_login_del_lector_va_a_su_panel(client, da_vinci):
    correr("--sin-datos-demo")
    respuesta = client.post(reverse("web:ingresar"), {
        "email": EMAIL, "password": "DemoInstituto2026",
    })
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("web:panel_instituto")
    panel = client.get(respuesta.url)
    assert panel.status_code == 200
    html = panel.content.decode()
    assert "Panel instituto" in html
    assert da_vinci.nombre in html
    # Solo lectura: nada del panel del equipo ni del admin.
    assert client.get(reverse("web:panel")).url == reverse("web:inicio")
    assert client.post(reverse("web:panel_instituto")).status_code == 405
