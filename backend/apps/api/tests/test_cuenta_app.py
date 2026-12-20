"""API de «Mis favoritos» y «Mis consultas» para la app (Bloque 4)."""
from datetime import date

import pytest

from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio, OfertaSede
from apps.interacciones import services
from apps.interacciones.models import Favorito, Lead, MensajeLead

pytestmark = pytest.mark.django_db


def url(nombre, *args):
    return reverse(f"api:cuenta:{nombre}", args=args)


@pytest.fixture
def publicada(carrera, sede):
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    OfertaSede.objects.create(
        carrera=carrera, sede=sede,
        modalidad=OfertaSede.Modalidad.PRESENCIAL, turnos="noche",
    )
    return carrera


@pytest.fixture
def convenio(publicada):
    return Convenio.objects.create(
        instituto=publicada.instituto,
        tipo=Convenio.Tipo.PILOTO,
        email_contacto="admisiones@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )


@pytest.fixture
def lead(estudiante, publicada, convenio):
    lead, _ = services.solicitar_informacion(
        estudiante, publicada, consentimiento=True, consulta="¿Hay cupo?"
    )
    return lead


@pytest.fixture
def otra(django_user_model):
    return django_user_model.objects.create_user(
        email="otra@example.com", password="clave-segura-123",
        nombre="Sol", declara_mayor_18=True,
    )


def responder(lead, texto="Sí, hay cupo."):
    return services.responder_como_instituto(lead, texto, por_enlace=False)


@pytest.mark.parametrize("nombre,args", [
    ("favoritos", ()), ("solicitudes", ()), ("consultas", ()),
    ("consulta", (1,)),
])
def test_pide_sesion(api, nombre, args):
    assert api.get(url(nombre, *args)).status_code == 401


# ---------------------------------------------------------------------
# Mis favoritos
# ---------------------------------------------------------------------
class FavoritosTests:
    def test_lista_y_marca_las_no_publicadas(
        self, api_logueada, estudiante, publicada, otra
    ):
        Favorito.objects.create(usuario=estudiante, carrera=publicada)
        Favorito.objects.create(usuario=otra, carrera=publicada)
        datos = api_logueada.get(url("favoritos")).data
        assert len(datos) == 1
        assert datos[0]["carrera"]["nombre"] == publicada.nombre
        assert datos[0]["carrera"]["publicada"] is True
        assert datos[0]["carrera"]["instituto"]["nombre"]

        publicada.estado = Carrera.Estado.DADA_DE_BAJA
        publicada.save()
        datos = api_logueada.get(url("favoritos")).data
        assert datos[0]["carrera"]["publicada"] is False

    def test_quitar(self, api_logueada, estudiante, publicada):
        Favorito.objects.create(usuario=estudiante, carrera=publicada)
        respuesta = api_logueada.delete(url("favorito", publicada.pk))
        assert respuesta.status_code == 204
        assert not Favorito.objects.exists()
        # Ya no estaba: 404.
        respuesta = api_logueada.delete(url("favorito", publicada.pk))
        assert respuesta.status_code == 404


class SolicitudesTests:
    def test_lista_solo_las_propias(self, api_logueada, lead, otra):
        datos = api_logueada.get(url("solicitudes")).data
        assert [s["id"] for s in datos] == [lead.pk]
        assert datos[0]["estado"] == Lead.Estado.ENVIADO
        assert datos[0]["estado_nombre"] == "Enviado"
        assert datos[0]["revocado_en"] is None

    def test_revocar_dos_veces(self, api_logueada, lead, mailoutbox):
        primera = api_logueada.post(url("revocar", lead.pk))
        assert primera.status_code == 200
        assert primera.data["revocado"] is True
        assert primera.data["solicitud"]["estado"] == Lead.Estado.REVOCADO
        assert primera.data["solicitud"]["revocado_en"]

        segunda = api_logueada.post(url("revocar", lead.pk))
        assert segunda.data["revocado"] is False

    def test_no_revoca_la_de_otra(self, api, otra, lead):
        api.force_authenticate(user=otra)
        assert api.post(url("revocar", lead.pk)).status_code == 404
        lead.refresh_from_db()
        assert lead.estado == Lead.Estado.ENVIADO


# ---------------------------------------------------------------------
# Mis consultas
# ---------------------------------------------------------------------
class ConsultasTests:
    def test_listado_con_sin_leer(self, api_logueada, lead):
        responder(lead)
        datos = api_logueada.get(url("consultas")).data
        assert len(datos) == 1
        assert datos[0]["id"] == lead.pk
        assert datos[0]["sin_leer"] == 1
        assert datos[0]["cantidad_mensajes"] == 2
        assert datos[0]["ultima_actividad"]

    def test_abrir_el_hilo_marca_leidas(self, api_logueada, lead):
        responder(lead)
        perfil = api_logueada.get(reverse("api:perfil:detalle")).data
        assert perfil["consultas_sin_leer"] == 1

        datos = api_logueada.get(url("consulta", lead.pk)).data
        assert [m["propio"] for m in datos["mensajes"]] == [True, False]
        assert datos["mensajes"][0]["cuerpo"] == "¿Hay cupo?"
        assert datos["hilo_abierto"] is True
        assert datos["estado"] == Lead.Estado.EN_CONVERSACION

        perfil = api_logueada.get(reverse("api:perfil:detalle")).data
        assert perfil["consultas_sin_leer"] == 0
        assert not MensajeLead.objects.filter(
            remitente_tipo=MensajeLead.Remitente.INSTITUTO,
            leido_en__isnull=True,
        ).exists()

    def test_hilo_de_otra_da_404(self, api, otra, lead):
        api.force_authenticate(user=otra)
        assert api.get(url("consulta", lead.pk)).status_code == 404
        respuesta = api.post(
            url("mensajes", lead.pk), {"cuerpo": "Hola"}, format="json"
        )
        assert respuesta.status_code == 404

    def test_enviar_mensaje(self, api_logueada, lead, mailoutbox):
        respuesta = api_logueada.post(
            url("mensajes", lead.pk), {"cuerpo": "¿Y turno tarde?"},
            format="json",
        )
        assert respuesta.status_code == 201
        assert respuesta.data["mensajes"][-1]["cuerpo"] == "¿Y turno tarde?"
        assert respuesta.data["mensajes"][-1]["propio"] is True

    @pytest.mark.parametrize("cuerpo,texto", [
        ("   ", "Escribí un mensaje."),
        ("x" * (services.LARGO_MAXIMO_MENSAJE + 1), "no puede superar"),
    ])
    def test_mensaje_invalido(self, api_logueada, lead, cuerpo, texto):
        respuesta = api_logueada.post(
            url("mensajes", lead.pk), {"cuerpo": cuerpo}, format="json"
        )
        assert respuesta.status_code == 400
        assert respuesta.data["code"] == "mensaje_no_permitido"
        assert texto in respuesta.data["detail"]

    def test_cerrar_dos_veces_y_no_escribir_mas(self, api_logueada, lead):
        primera = api_logueada.post(url("cerrar", lead.pk))
        assert primera.data["cerrada"] is True
        assert primera.data["consulta"]["estado"] == Lead.Estado.CERRADO
        assert primera.data["consulta"]["hilo_abierto"] is False
        assert primera.data["consulta"]["cerrado_en"]

        segunda = api_logueada.post(url("cerrar", lead.pk))
        assert segunda.data["cerrada"] is False

        respuesta = api_logueada.post(
            url("mensajes", lead.pk), {"cuerpo": "Hola"}, format="json"
        )
        assert respuesta.status_code == 400
        assert "no admite mensajes" in respuesta.data["detail"]

    def test_cerrada_permite_volver_a_consultar(self, api_logueada, lead):
        """Cerrar no bloquea: se puede pedir información de nuevo."""
        api_logueada.post(url("cerrar", lead.pk))
        ficha = reverse(
            "api:catalogo:carrera-detail", args=[lead.carrera_id]
        )
        solicitar = reverse(
            "api:catalogo:carrera-solicitar-informacion",
            args=[lead.carrera_id],
        )
        assert api_logueada.get(ficha).data["lead_activo"] is None

        # La consulta nueva pide su propio consentimiento.
        assert api_logueada.post(
            solicitar, {"consentimiento": False}, format="json"
        ).status_code == 400
        respuesta = api_logueada.post(
            solicitar, {"consentimiento": True, "consulta": "Otra duda"},
            format="json",
        )

        assert respuesta.data["creado"] is True
        nuevo = respuesta.data["lead"]["id"]
        assert nuevo != lead.pk
        assert api_logueada.get(ficha).data["lead_activo"]["id"] == nuevo
        lead.refresh_from_db()
        assert lead.estado == lead.Estado.CERRADO

    def test_revocada_no_admite_mensajes(self, api_logueada, lead):
        services.revocar_consentimiento(lead)
        respuesta = api_logueada.post(
            url("mensajes", lead.pk), {"cuerpo": "Hola"}, format="json"
        )
        assert respuesta.status_code == 400
        assert "Revocaste el permiso" in respuesta.data["detail"]

    def test_lector_institucional_usa_el_panel(self, api, otra):
        otra.rol = "lector_institucional"
        otra.save()
        api.force_authenticate(user=otra)
        respuesta = api.get(url("consultas"))
        assert respuesta.status_code == 403
        assert "panel institucional" in respuesta.data["detail"]
