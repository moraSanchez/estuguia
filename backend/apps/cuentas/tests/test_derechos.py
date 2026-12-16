"""Derechos de acceso y supresión de la Ley 25.326 (RF12, CU10)."""
import io
import json
import zipfile
from datetime import date

import pytest

from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio
from apps.comunidad.models import Publicacion, PublicacionGuardada
from apps.cuentas import derechos
from apps.cuentas.models import Usuario
from apps.estadisticas.models import EventoUso
from apps.interacciones import services as interacciones
from apps.interacciones.models import Favorito, Lead
from apps.vocacional.models import TestResultado

pytestmark = pytest.mark.django_db
CLAVE = "clave-segura-123"


@pytest.fixture
def publicada(carrera):
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    return carrera


@pytest.fixture
def convenio(publicada):
    return Convenio.objects.create(
        instituto=publicada.instituto, tipo=Convenio.Tipo.PILOTO,
        email_contacto="admisiones@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )


@pytest.fixture
def con_datos(estudiante, publicada, convenio):
    """Estudiante con favorito, lead enviado, test, evento y reseña."""
    Favorito.objects.create(usuario=estudiante, carrera=publicada)
    interacciones.solicitar_informacion(
        estudiante, publicada, consentimiento=True
    )
    TestResultado.objects.create(
        usuario=estudiante, version_test=1,
        puntajes={"codigo": "IRC"},
    )
    Publicacion.objects.create(
        autor=estudiante, tipo=Publicacion.Tipo.RESENA,
        titulo="Muy buena cursada", texto="Recomendable.",
        instituto=publicada.instituto, puntaje=5,
    )
    mail.outbox.clear()
    return estudiante


# ---------------------------------------------------------------------
# Derecho de acceso
# ---------------------------------------------------------------------
class ExportacionTests:
    def test_datos_personales_incluye_todas_las_secciones(self, con_datos):
        datos = derechos.datos_personales(con_datos)

        assert datos["perfil"]["email"] == con_datos.email
        assert datos["test_vocacional"][0]["puntajes"] == {"codigo": "IRC"}
        assert datos["favoritos"][0]["carrera"] == "Analista de Sistemas"
        solicitud = datos["solicitudes_de_informacion"][0]
        assert solicitud["estado"] == "Enviado"
        assert [e["tipo"] for e in datos["actividad"]] == [
            "Solicitud de información"
        ]
        resena = datos["comunidad"]["publicaciones"][0]
        assert resena["titulo"] == "Muy buena cursada"
        PublicacionGuardada.objects.create(
            usuario=con_datos, publicacion=Publicacion.objects.get()
        )
        guardadas = derechos.datos_personales(con_datos)["comunidad"][
            "guardadas"]
        assert guardadas[0]["publicacion"] == "Muy buena cursada"

    def test_no_incluye_datos_de_otras_personas(
        self, con_datos, django_user_model, publicada
    ):
        otra = django_user_model.objects.create_user(
            email="otra@example.com", password=CLAVE, nombre="Sol",
        )
        Favorito.objects.create(usuario=otra, carrera=publicada)
        texto = derechos.exportar_json(con_datos).decode("utf-8")
        assert "otra@example.com" not in texto
        assert len(json.loads(texto)["favoritos"]) == 1

    def test_csv_es_un_zip_con_un_archivo_por_seccion(self, con_datos):
        contenido = derechos.exportar_csv(con_datos)
        with zipfile.ZipFile(io.BytesIO(contenido)) as zip_:
            nombres = set(zip_.namelist())
            perfil = zip_.read("perfil.csv").decode("utf-8-sig")
        assert {
            "perfil.csv", "test_vocacional.csv", "favoritos.csv",
            "solicitudes_de_informacion.csv", "actividad.csv",
        } <= nombres
        assert con_datos.email in perfil

    def test_descarga_requiere_sesion(self, client):
        respuesta = client.get(reverse("web:descargar_mis_datos"))
        assert respuesta.status_code == 302
        assert reverse("web:ingresar") in respuesta.url

    @pytest.mark.parametrize("formato,tipo,extension", [
        ("json", "application/json", ".json"),
        ("csv", "application/zip", ".zip"),
    ])
    def test_descarga_desde_el_perfil(
        self, client, con_datos, formato, tipo, extension
    ):
        client.force_login(con_datos)
        respuesta = client.get(
            reverse("web:descargar_mis_datos"), {"formato": formato}
        )
        assert respuesta.status_code == 200
        assert respuesta["Content-Type"] == tipo
        assert respuesta["Content-Disposition"].endswith(extension + '"')
        assert respuesta["Cache-Control"] == "no-store"

    def test_perfil_muestra_las_opciones(self, client, estudiante):
        client.force_login(estudiante)
        html = client.get(reverse("web:perfil")).content.decode()
        assert reverse("web:descargar_mis_datos") in html
        assert reverse("web:eliminar_cuenta") in html


# ---------------------------------------------------------------------
# Derecho de supresión
# ---------------------------------------------------------------------
class EliminarCuentaTests:
    def _eliminar(self, client, confirmacion="ELIMINAR", contrasena=CLAVE):
        return client.post(
            reverse("web:eliminar_cuenta"),
            {"confirmacion": confirmacion, "contrasena": contrasena},
        )

    def test_pide_la_frase_de_confirmacion(self, client, estudiante):
        client.force_login(estudiante)
        self._eliminar(client, confirmacion="dale")
        assert Usuario.objects.filter(pk=estudiante.pk).exists()

    def test_pide_la_contrasena(self, client, estudiante):
        client.force_login(estudiante)
        self._eliminar(client, contrasena="otra-clave")
        assert Usuario.objects.filter(pk=estudiante.pk).exists()

    def test_solo_post(self, client, estudiante):
        client.force_login(estudiante)
        respuesta = client.get(reverse("web:eliminar_cuenta"))
        assert respuesta.status_code == 405

    def test_borra_la_cuenta_y_sus_datos(self, client, con_datos):
        pk = con_datos.pk
        client.force_login(con_datos)

        respuesta = self._eliminar(client)

        assert respuesta.status_code == 302
        assert respuesta.url == reverse("web:inicio")
        assert not Usuario.objects.filter(pk=pk).exists()
        assert not Favorito.objects.filter(usuario_id=pk).exists()
        assert not Lead.objects.filter(usuario_id=pk).exists()
        assert not TestResultado.objects.filter(usuario_id=pk).exists()
        assert not Publicacion.objects.filter(autor_id=pk).exists()
        # Cierra la sesión.
        respuesta = client.get(reverse("web:perfil"))
        assert respuesta.status_code == 302

    def test_avisa_a_los_institutos_que_recibieron_datos(
        self, client, con_datos
    ):
        client.force_login(con_datos)
        self._eliminar(client)
        assert [c.to for c in mail.outbox] == [
            ["admisiones@instituto.example"]
        ]
        assert "revoc" in mail.outbox[0].body.lower()

    def test_las_estadisticas_quedan_anonimas(self, client, con_datos):
        client.force_login(con_datos)
        self._eliminar(client)
        evento = EventoUso.objects.get()
        assert evento.usuario is None
        assert evento.tipo == EventoUso.Tipo.SOLICITUD_INFORMACION

    def test_cuenta_de_google_sin_contrasena(
        self, client, django_user_model
    ):
        usuario = django_user_model.objects.create_user(
            email="google@example.com", nombre="Ana",
            google_sub="123", declara_mayor_18=True,
        )
        client.force_login(usuario)
        html = client.get(reverse("web:perfil")).content.decode()
        assert 'name="contrasena"' not in html
        self._eliminar(client, contrasena="")
        assert not Usuario.objects.filter(pk=usuario.pk).exists()

    def test_el_equipo_no_se_da_de_baja_desde_el_perfil(
        self, client, administradora
    ):
        client.force_login(administradora)
        html = client.get(reverse("web:perfil")).content.decode()
        assert reverse("web:eliminar_cuenta") not in html
        self._eliminar(client)
        assert Usuario.objects.filter(pk=administradora.pk).exists()
