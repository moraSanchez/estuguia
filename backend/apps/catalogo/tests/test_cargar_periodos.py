"""Comando cargar_periodos_inscripcion."""
from datetime import date
from io import StringIO

import pytest

from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.catalogo.models import Carrera, PeriodoInscripcion
from apps.trazabilidad.models import Auditoria, FuenteDato

pytestmark = pytest.mark.django_db
INICIO, FIN = date(2027, 2, 15), date(2027, 3, 15)
PAGINA = "https://instituto.example/inscripcion"


@pytest.fixture
def publicadas(carrera):
    """Dos carreras publicadas del mismo instituto."""
    carrera.estado = Carrera.Estado.PUBLICADA
    carrera.verificado_en = timezone.now()
    carrera.save()
    otra = Carrera.objects.create(
        instituto=carrera.instituto, area=carrera.area, nombre="Enfermería",
        titulo="Enfermero/a", duracion_anios=3, fuente=carrera.fuente,
        estado=Carrera.Estado.PUBLICADA, verificado_en=timezone.now(),
    )
    return [carrera, otra]


@pytest.fixture
def correr(administradora):
    def _correr(carreras, *extra, inicio="2027-02-15", fin="2027-03-15",
                admin=administradora.email, fuente=PAGINA):
        salida = StringIO()
        call_command(
            "cargar_periodos_inscripcion",
            "--carreras", *[str(getattr(c, "pk", c)) for c in carreras],
            "--ciclo", "2027", "--inicio", inicio, "--fin", fin,
            "--fuente", fuente, "--tipo-fuente", "sitio_web_oficial",
            "--admin", admin, *extra, stdout=salida,
        )
        return salida.getvalue()
    return _correr


def test_carga_con_fuente_y_auditoria(correr, publicadas, administradora):
    verificado = publicadas[0].verificado_en
    assert "Cargadas: 2" in correr(publicadas)
    for carrera in publicadas:
        periodo = carrera.periodos_inscripcion.get()
        assert periodo.ciclo_lectivo == 2027
        assert (periodo.fecha_inicio, periodo.fecha_fin) == (INICIO, FIN)
        assert periodo.fuente.url_o_documento == PAGINA
        assert periodo.fuente.fecha_obtencion == timezone.localdate()
        auditoria = Auditoria.objects.filter(
            entidad="catalogo.PeriodoInscripcion", entidad_id=periodo.pk
        )
        assert auditoria.filter(
            campo="fecha_inicio", valor_nuevo="2027-02-15",
            admin=administradora, fuente=periodo.fuente,
        ).exists()
    publicadas[0].refresh_from_db()
    assert publicadas[0].verificado_en == verificado


def test_repetirlo_no_duplica(correr, publicadas):
    correr(publicadas)
    antes = (FuenteDato.objects.count(), Auditoria.objects.count())
    assert "Ya tenían estas fechas: 2" in correr(publicadas)
    assert PeriodoInscripcion.objects.count() == 2
    assert (FuenteDato.objects.count(), Auditoria.objects.count()) == antes


def test_respeta_las_fechas_ya_cargadas(correr, publicadas, fuente):
    previo = PeriodoInscripcion.objects.create(
        carrera=publicadas[0], ciclo_lectivo=2027, fuente=fuente,
        fecha_inicio=date(2027, 2, 18), fecha_fin=date(2027, 4, 1),
    )
    salida = correr(publicadas)
    assert "no se tocaron): 1" in salida and "Cargadas: 1" in salida
    assert publicadas[0].periodos_inscripcion.get() == previo
    previo.refresh_from_db()
    assert previo.fecha_inicio == date(2027, 2, 18)


def test_no_toca_borradores(correr, carrera):
    assert "No publicadas" in correr([carrera])
    assert not PeriodoInscripcion.objects.exists()


def test_simular_no_guarda(correr, publicadas):
    salida = correr(publicadas, "--simular")
    assert "Cargadas: 2" in salida and "Simulación" in salida
    assert not PeriodoInscripcion.objects.exists()
    assert not FuenteDato.objects.filter(url_o_documento=PAGINA).exists()


def test_datos_invalidos_no_guardan_nada(correr, publicadas):
    with pytest.raises(CommandError, match="999999"):
        correr([*publicadas, 999999])
    with pytest.raises(CommandError):
        correr(publicadas, inicio="2027-03-15", fin="2027-02-15")
    with pytest.raises(CommandError):
        correr(publicadas, inicio="15/02/2027")
    with pytest.raises(CommandError):
        correr(publicadas, fuente=" ")
    with pytest.raises(CommandError, match="administradora"):
        correr(publicadas, admin="nadie@example.com")
    assert not PeriodoInscripcion.objects.exists()
    assert not FuenteDato.objects.filter(url_o_documento=PAGINA).exists()
