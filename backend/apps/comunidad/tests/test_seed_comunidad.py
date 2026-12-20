"""Comando seed_comunidad_demo."""
import re
from io import StringIO

import pytest
from rest_framework.test import APIClient

from django.core import mail
from django.core.management import CommandError, call_command
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio, OfertaSede
from apps.comunidad import semilla, services
from apps.comunidad.models import Publicacion, Respuesta, Voto
from apps.cuentas.models import Usuario
from apps.estadisticas.models import EventoUso
from apps.interacciones.models import Favorito, Lead, MensajeLead

pytestmark = pytest.mark.django_db
CLAVE = "mate-y-apuntes-2027"
ETIQUETAS = re.compile(r"demo\b|simula|semilla|\bseed|fictici", re.I)


@pytest.fixture
def da_vinci(carrera, sede):
    instituto = carrera.instituto
    instituto.nombre = "Leonardo Da Vinci Esc. Sup. de Arte Multimedial"
    instituto.save()
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    OfertaSede.objects.create(
        carrera=carrera, sede=sede, turnos="noche",
        modalidad=OfertaSede.Modalidad.PRESENCIAL,
    )
    Convenio.objects.create(
        instituto=instituto, tipo=Convenio.Tipo.PILOTO,
        email_contacto="contacto@instituto.example",
        fecha_inicio=timezone.localdate(),
    )
    return instituto


@pytest.fixture
def real(django_user_model):
    return django_user_model.objects.create_user(
        email="persona@example.com", password="clave-segura-123",
        nombre="Martín Gómez", declara_mayor_18=True,
    )


def correr(*args):
    salida = StringIO()
    call_command("seed_comunidad_demo", *args, stdout=salida)
    return salida.getvalue()


def cantidades():
    return [
        modelo.objects.count()
        for modelo in (Usuario, Publicacion, Respuesta, Voto, Lead,
                       MensajeLead)
    ]


class CargaTests:
    def test_carga_comunidad_y_conversaciones(self, da_vinci):
        correr()
        assert semilla.cuentas().count() == len(semilla.PERSONAS)
        for persona in semilla.cuentas():
            assert persona.is_active and not persona.verificacion_pendiente
            assert persona.rol == Usuario.Rol.ESTUDIANTE
            assert not persona.has_usable_password()
        assert Publicacion.objects.count() == len(semilla.PUBLICACIONES)
        assert Publicacion.objects.filter(instituto=da_vinci).count() == 1
        assert set(Lead.objects.values_list("estado", flat=True)) == {
            Lead.Estado.EN_CONVERSACION, Lead.Estado.CERRADO,
        }
        assert MensajeLead.objects.filter(
            cuerpo__contains="dura 3 años y la modalidad es presencial"
        ).exists()

    def test_no_manda_correos_ni_altera_la_popularidad(
        self, da_vinci, settings
    ):
        # Aunque el envío real esté habilitado.
        settings.LEADS_ENVIO_SIMULADO = False
        correr()
        assert mail.outbox == []
        assert not EventoUso.objects.exists()
        assert not Favorito.objects.exists()
        assert not Publicacion.objects.filter(tipo="resena").exists()

    def test_repetirlo_no_duplica(self, da_vinci):
        correr()
        antes = cantidades()
        assert "0 cuenta(s), 0 consulta(s)" in correr()
        assert cantidades() == antes

    def test_fechas_coherentes(self, da_vinci):
        correr()
        ahora = timezone.now()
        for publicacion in Publicacion.objects.all():
            assert publicacion.autor.fecha_alta < publicacion.creada_en
            anterior = publicacion.creada_en
            for respuesta in publicacion.respuestas.all():
                assert anterior < respuesta.creada_en < ahora
                assert respuesta.autor.fecha_alta < respuesta.creada_en
                anterior = respuesta.creada_en
            for voto in publicacion.votos.all():
                assert voto.usuario_id != publicacion.autor_id
                assert publicacion.creada_en < voto.creado_en <= ahora
        for lead in Lead.objects.all():
            mensajes = list(lead.mensajes.all())
            assert lead.consentimiento_en == mensajes[0].creado_en
            assert mensajes[0].creado_en < lead.visto_en
            assert lead.visto_en < mensajes[1].creado_en
            for mensaje, siguiente in zip(mensajes, mensajes[1:]):
                assert mensaje.creado_en < mensaje.leido_en
                assert mensaje.leido_en < siguiente.creado_en < ahora
            assert lead.token_vigente

    def test_sin_da_vinci_carga_el_resto_y_avisa(self):
        assert "Sin conversaciones" in correr()
        assert not Lead.objects.exists()
        assert Publicacion.objects.count() == (
            len(semilla.PUBLICACIONES) - 1
        )


class BorradoTests:
    def test_clean_solo_borra_lo_cargado(self, da_vinci, real):
        propia = services.crear_publicacion(
            real, tipo="consulta", titulo="¿Turno noche?", texto="Consulta",
            relacion="aspirante", categoria="cursada", publicar=True,
        )
        antes = cantidades()
        correr()
        correr("--clean")
        assert cantidades() == antes
        assert Publicacion.objects.get() == propia
        assert Usuario.objects.get() == real

    def test_reset_vuelve_a_cargar(self, da_vinci):
        correr()
        antes = cantidades()
        Publicacion.objects.first().delete()
        correr("--reset")
        assert cantidades() == antes

    def test_avisa_si_borraria_respuestas_reales(self, da_vinci, real):
        correr()
        services.responder(
            Publicacion.objects.first(), real, texto="Me sumo a la duda.",
            relacion="aspirante",
        )
        antes = cantidades()
        for modo in ("--clean", "--reset"):
            with pytest.raises(CommandError, match="personas reales"):
                correr(modo)
        assert cantidades() == antes
        correr("--clean", "--forzar")
        assert not semilla.cuentas().exists()


class PasswordTests:
    def test_solo_habilita_a_la_protagonista(self, da_vinci):
        correr("--password", CLAVE)
        con_clave = [
            u.email for u in semilla.cuentas() if u.has_usable_password()
        ]
        assert con_clave == [semilla.correo(semilla.PROTAGONISTA)]

    def test_rechaza_una_clave_debil(self, da_vinci):
        with pytest.raises(CommandError):
            correr("--password", "12345678")
        assert not semilla.cuentas().exists()


def test_ninguna_pantalla_muestra_que_es_contenido_cargado(
    client, cliente_admin, da_vinci
):
    """Sitio y API (lo que usa Android), con los datos cargados."""
    correr()
    protagonista = semilla.cuentas().get(
        email=semilla.correo(semilla.PROTAGONISTA)
    )
    moderacion = cliente_admin.get(reverse("web:panel_moderacion"))
    client.force_login(protagonista)
    lead = protagonista.leads.get()
    respuestas = [moderacion] + [client.get(url) for url in [
        reverse("web:comunidad"),
        reverse("web:mis_consultas"),
        reverse("web:mi_consulta", args=[lead.pk]),
        reverse("web:consulta_instituto", args=[lead.token_acceso]),
    ]]

    app = APIClient()
    app.force_authenticate(protagonista)
    respuestas += [app.get(url) for url in [
        reverse("api:comunidad:publicaciones"),
        reverse("api:cuenta:consultas"),
        reverse("api:cuenta:consulta", args=[lead.pk]),
    ]]
    for respuesta in respuestas:
        assert respuesta.status_code == 200
        encontrada = ETIQUETAS.search(respuesta.content.decode())
        assert encontrada is None, encontrada
    assert "Lucía F." in respuestas[1].content.decode()
