"""Carga manual verificada de institutos piloto (Sección 5.3, RF14, RF15)."""
import pytest

from apps.catalogo.ingesta.carga_verificada import cargar_instituto
from apps.catalogo.models import Carrera, Convenio, OfertaSede
from apps.interacciones.services import acepta_leads
from apps.trazabilidad.models import Auditoria, FuenteDato

pytestmark = pytest.mark.django_db


@pytest.fixture
def datos(instituto, sede, area, carrera):
    """Datos de prueba: corrige el borrador ``carrera`` y suma otra."""
    instituto.cue = "0299999"
    instituto.save()
    duplicada = Carrera.objects.create(
        instituto=instituto, nombre="Analista de Sistemas Duración",
        fuente=carrera.fuente,
    )
    return {
        "cue": instituto.cue,
        "instituto": {
            "nombre": "Instituto Oficial",
            "sitio_web": "https://instituto.example/carreras",
            "email_contacto": "informes@instituto.example",
            "telefono": "011 4000-0000",
        },
        "fuente_contacto": "https://instituto.example/contacto",
        "sede_contiene": sede.direccion[:6],
        "convenio": {
            "tipo": Convenio.Tipo.PILOTO,
            "email_contacto": "piloto@estuguia.com.ar",
            "documento": "Convenio piloto de prueba",
        },
        "carreras": [
            {
                "reusar_pk": carrera.pk,
                "nombre": "Analista de Sistemas",
                "titulo": "Analista de Sistemas",
                "duracion_anios": 3,
                "area": area.nombre,
                "modalidad": OfertaSede.Modalidad.PRESENCIAL,
                "turnos": "noche",
                "fuente": "https://instituto.example/analista",
            },
            {
                "nombre": "Ciencia de Datos",
                "titulo": "Técnico Superior en Ciencia de Datos",
                "duracion_anios": 2,
                "area": area.nombre,
                "modalidad": OfertaSede.Modalidad.A_DISTANCIA,
                "turnos": "",
                "fuente": "https://instituto.example/datos",
            },
        ],
        "dar_de_baja": [duplicada.pk],
    }


class CargaVerificadaTests:
    def test_publica_con_fuente_auditoria_y_convenio(
        self, datos, instituto, administradora
    ):
        resumen = cargar_instituto(datos, admin=administradora)

        assert resumen.publicadas == ["Analista de Sistemas",
                                      "Ciencia de Datos"]
        assert resumen.dadas_de_baja == 1
        assert resumen.convenio_creado

        instituto.refresh_from_db()
        assert instituto.nombre == "Instituto Oficial"
        assert instituto.convenio_activo
        assert instituto.verificado_en is not None
        assert acepta_leads(instituto)

        publicadas = Carrera.objects.filter(
            instituto=instituto, estado=Carrera.Estado.PUBLICADA
        )
        assert publicadas.count() == 2
        for carrera in publicadas:
            assert carrera.verificado_en is not None
            assert carrera.fuente.tipo == FuenteDato.Tipo.SITIO_WEB_OFICIAL
            assert carrera.ofertas.count() == 1
            assert Auditoria.objects.filter(
                entidad="catalogo.Carrera", entidad_id=carrera.pk,
                admin=administradora, fuente=carrera.fuente,
            ).exists()

        nueva = publicadas.get(nombre="Ciencia de Datos")
        assert nueva.fuente.url_o_documento == (
            "https://instituto.example/datos"
        )
        assert Auditoria.objects.filter(
            entidad="catalogo.Convenio", admin=administradora
        ).exists()
        assert Auditoria.objects.filter(
            entidad="catalogo.Instituto", entidad_id=instituto.pk,
            campo="nombre", valor_nuevo="Instituto Oficial",
        ).exists()

    def test_es_idempotente(self, datos, instituto, administradora):
        cargar_instituto(datos, admin=administradora)
        resumen = cargar_instituto(datos, admin=administradora)

        assert not resumen.convenio_creado
        assert resumen.dadas_de_baja == 0
        assert Carrera.objects.filter(
            instituto=instituto, estado=Carrera.Estado.PUBLICADA
        ).count() == 2
        assert Convenio.objects.filter(instituto=instituto).count() == 1
        assert OfertaSede.objects.filter(
            carrera__instituto=instituto
        ).count() == 2

    def test_carrera_incompleta_no_carga_nada(
        self, datos, instituto, administradora
    ):
        datos["carreras"][1]["titulo"] = ""
        resumen = cargar_instituto(datos, admin=administradora)

        assert resumen.incompletas
        assert not Carrera.objects.filter(
            estado=Carrera.Estado.PUBLICADA
        ).exists()
        assert not Convenio.objects.exists()
        instituto.refresh_from_db()
        assert instituto.nombre != "Instituto Oficial"
