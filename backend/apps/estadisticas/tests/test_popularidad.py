"""Indicadores de popularidad para estudiantes con umbral mínimo de
privacidad (RF13, Sección 3.3)."""
from datetime import timedelta

import pytest

from django.utils import timezone

from apps.catalogo.models import (
    Carrera,
    Instituto,
    Localidad,
    OfertaSede,
    Sede,
)
from apps.estadisticas import selectors
from apps.estadisticas.models import EventoUso
from apps.interacciones.models import Favorito

pytestmark = pytest.mark.django_db
Tipo = EventoUso.Tipo


@pytest.fixture(autouse=True)
def umbral_tres(settings):
    settings.ESTADISTICAS_UMBRAL_MINIMO = 3


def guardar(carrera, usuarios, hace_dias=0):
    for usuario in usuarios:
        favorito = Favorito.objects.create(usuario=usuario, carrera=carrera)
        if hace_dias:
            Favorito.objects.filter(pk=favorito.pk).update(
                fecha=timezone.now() - timedelta(days=hace_dias)
            )


def eventos(carrera, tipo, cantidad, hace_dias=0):
    dia = timezone.localdate() - timedelta(days=hace_dias)
    EventoUso.objects.bulk_create([
        EventoUso(
            tipo=tipo, carrera=carrera, instituto_id=carrera.instituto_id,
            visitante=f"v{tipo}{carrera.pk}-{i}", dia=dia,
        )
        for i in range(cantidad)
    ])


@pytest.fixture
def en_lomas(publicada, area, fuente):
    """Otra carrera publicada con sede en Lomas de Zamora (GBA)."""
    localidad = Localidad.objects.create(
        nombre="Banfield", partido="Lomas de Zamora", provincia="Buenos Aires"
    )
    instituto = Instituto.objects.create(
        nombre="Instituto del Sur", gestion=Instituto.Gestion.ESTATAL
    )
    sede = Sede.objects.create(
        instituto=instituto, direccion="Calle 1", localidad=localidad
    )
    carrera = Carrera.objects.create(
        instituto=instituto, area=area, nombre="Enfermería",
        titulo="Enfermero/a", duracion_anios=3, fuente=fuente,
        estado=Carrera.Estado.PUBLICADA, verificado_en=timezone.now(),
    )
    OfertaSede.objects.create(
        carrera=carrera, sede=sede, modalidad=OfertaSede.Modalidad.PRESENCIAL
    )
    return carrera


class MasGuardadasTests:
    def test_respeta_el_umbral(self, publicada, crear_usuarios):
        guardar(publicada, crear_usuarios(2))
        assert selectors.mas_guardadas_semana() == []

        guardar(publicada, crear_usuarios(1))
        resultado = selectors.mas_guardadas_semana()
        assert resultado == [publicada]
        assert resultado[0].guardadas_semana == 3

    def test_solo_la_ultima_semana(self, publicada, crear_usuarios):
        guardar(publicada, crear_usuarios(5), hace_dias=10)
        assert selectors.mas_guardadas_semana() == []

    def test_orden_por_personas(self, publicada, en_lomas, crear_usuarios):
        guardar(publicada, crear_usuarios(3))
        guardar(en_lomas, crear_usuarios(5))
        assert selectors.mas_guardadas_semana() == [en_lomas, publicada]

    def test_no_incluye_no_publicadas(self, publicada, crear_usuarios):
        guardar(publicada, crear_usuarios(4))
        publicada.estado = Carrera.Estado.BORRADOR
        publicada.save(update_fields=["estado"])
        assert selectors.mas_guardadas_semana() == []


class TendenciaTests:
    def test_respeta_el_umbral_de_personas(self, publicada):
        eventos(publicada, Tipo.VISTA_CARRERA, 2)
        assert selectors.en_tendencia() == []
        eventos(publicada, Tipo.FAVORITO, 1)
        assert selectors.en_tendencia() == [publicada]

    def test_puntaje_pondera_favoritos_y_solicitudes(
        self, publicada, en_lomas
    ):
        eventos(publicada, Tipo.VISTA_CARRERA, 6)
        eventos(en_lomas, Tipo.VISTA_CARRERA, 3)
        eventos(en_lomas, Tipo.SOLICITUD_INFORMACION, 1)
        # Palermo: 6 puntos; Lomas: 3 + 5 = 8.
        assert selectors.en_tendencia() == [en_lomas, publicada]

    def test_filtra_por_zona(self, publicada, en_lomas):
        eventos(publicada, Tipo.VISTA_CARRERA, 4)
        eventos(en_lomas, Tipo.VISTA_CARRERA, 4)
        assert selectors.en_tendencia(selectors.CABA) == [publicada]
        lomas = selectors.zona_de_localidad(
            en_lomas.ofertas.get().sede.localidad
        )
        assert lomas.nombre == "Lomas de Zamora"
        assert selectors.en_tendencia(lomas) == [en_lomas]

    def test_solo_la_ultima_semana(self, publicada):
        eventos(publicada, Tipo.VISTA_CARRERA, 5, hace_dias=8)
        assert selectors.en_tendencia() == []

    def test_insignias(self, publicada, en_lomas, crear_usuarios):
        guardar(publicada, crear_usuarios(3))
        eventos(en_lomas, Tipo.VISTA_CARRERA, 3)
        carreras = selectors.insignias([publicada, en_lomas])
        assert carreras[0].insignia_guardada
        assert not carreras[0].insignia_tendencia
        assert carreras[1].insignia_tendencia
        assert not carreras[1].insignia_guardada


class ZonaTests:
    def test_zona_del_perfil(self, rf, estudiante, localidad):
        request = rf.get("/")
        request.user = estudiante
        assert selectors.zona_para(request) == selectors.TODA_LA_ZONA
        estudiante.localidad = localidad  # Palermo, CABA
        assert selectors.zona_para(request) == selectors.CABA

    def test_zona_del_filtro(self, rf):
        from django.contrib.auth.models import AnonymousUser

        request = rf.get("/")
        request.user = AnonymousUser()
        assert selectors.zona_para(request, ["CABA"]) == selectors.CABA
        assert selectors.zona_para(request, ["Buenos Aires"]).nombre == "GBA"
        assert selectors.zona_para(
            request, ["CABA", "Buenos Aires"]
        ) == selectors.TODA_LA_ZONA


class InteresTests:
    def test_interes_carrera_con_umbral(self, publicada, crear_usuarios):
        guardar(publicada, crear_usuarios(2))
        assert selectors.interes_carrera(publicada) is None
        guardar(publicada, crear_usuarios(1))
        assert selectors.interes_carrera(publicada) == 3

    def test_interes_instituto_cuenta_personas(
        self, publicada, area, fuente, crear_usuarios
    ):
        otra = Carrera.objects.create(
            instituto=publicada.instituto, area=area, nombre="Diseño",
            titulo="Diseñador/a", duracion_anios=3, fuente=fuente,
            estado=Carrera.Estado.PUBLICADA, verificado_en=timezone.now(),
        )
        usuarios = crear_usuarios(2)
        guardar(publicada, usuarios)
        guardar(otra, usuarios)
        # 2 personas (4 favoritos): no supera el umbral de 3.
        assert selectors.interes_instituto(publicada.instituto) is None
        # Sin umbral, el total ya se ve (cada persona una vez).
        assert selectors.personas_favoritos_instituto(
            publicada.instituto
        ) == 2
        guardar(otra, crear_usuarios(1))
        assert selectors.interes_instituto(publicada.instituto) == 3
        assert selectors.personas_favoritos_instituto(
            publicada.instituto
        ) == 3
