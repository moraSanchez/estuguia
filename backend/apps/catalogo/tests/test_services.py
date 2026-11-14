"""Pruebas de las escrituras del catálogo (RF14, RF15)."""
from datetime import timedelta

import pytest

from django.utils import timezone

from apps.catalogo import services
from apps.catalogo.models import Carrera
from apps.trazabilidad.models import Auditoria

pytestmark = pytest.mark.django_db


def _carreras(*carreras):
    return Carrera.objects.filter(pk__in=[c.pk for c in carreras])


class PublicarCarrerasTests:
    def test_publica_y_verifica(self, carrera, administradora, fuente):
        antes = timezone.now()

        resultado = services.publicar_carreras(
            _carreras(carrera), admin=administradora
        )

        carrera.refresh_from_db()
        assert resultado.publicadas == 1
        assert resultado.incompletas == []
        assert carrera.estado == Carrera.Estado.PUBLICADA
        assert carrera.verificado_en >= antes
        assert not carrera.pendiente_de_actualizacion

    def test_queda_auditado_con_la_fuente_de_la_carrera(
        self, carrera, administradora, fuente
    ):
        services.publicar_carreras(_carreras(carrera), admin=administradora)

        registros = Auditoria.objects.filter(
            entidad="catalogo.Carrera", entidad_id=carrera.pk
        )
        assert {r.campo for r in registros} == {"estado", "verificado_en"}
        estado = registros.get(campo="estado")
        assert estado.valor_anterior == "borrador"
        assert estado.valor_nuevo == "publicada"
        assert estado.admin == administradora
        assert estado.fuente == fuente

    def test_republicar_renueva_la_verificacion(
        self, carrera, administradora
    ):
        hace_un_anio = timezone.now() - timedelta(days=365)
        carrera.estado = Carrera.Estado.PUBLICADA
        carrera.verificado_en = hace_un_anio
        carrera.save()
        assert carrera.pendiente_de_actualizacion

        services.publicar_carreras(_carreras(carrera), admin=administradora)

        carrera.refresh_from_db()
        assert carrera.verificado_en > hace_un_anio
        assert not carrera.pendiente_de_actualizacion
        # El estado no cambió: solo se audita la nueva verificación.
        assert set(
            Auditoria.objects.values_list("campo", flat=True)
        ) == {"verificado_en"}

    def test_queryset_con_distinct(self, carrera, sede, administradora):
        # El admin puede pasar un queryset con DISTINCT (filtro por
        # modalidad); FOR UPDATE no lo admite y el servicio lo evita.
        carrera.ofertas.create(sede=sede, modalidad="presencial")
        queryset = Carrera.objects.filter(
            ofertas__modalidad="presencial"
        ).distinct()

        assert services.publicar_carreras(
            queryset, admin=administradora
        ).publicadas == 1

    def test_no_publica_carreras_incompletas(
        self, carrera, instituto, fuente, administradora
    ):
        # Decisión 03: una carrera detectada por la ingesta puede no tener
        # área, título ni duración; así no se publica.
        borrador = Carrera.objects.create(
            instituto=instituto, nombre="Tecnicatura en Turismo",
            fuente=fuente,
        )

        resultado = services.publicar_carreras(
            _carreras(carrera, borrador), admin=administradora
        )

        borrador.refresh_from_db()
        assert resultado.publicadas == 1
        assert borrador.estado == Carrera.Estado.BORRADOR
        assert borrador.verificado_en is None
        [(omitida, faltantes)] = resultado.incompletas
        assert omitida == borrador
        assert faltantes == ["área de estudio", "título", "duración (años)"]
        assert not Auditoria.objects.filter(entidad_id=borrador.pk).exists()


class DarDeBajaCarrerasTests:
    def test_da_de_baja_sin_tocar_la_verificacion(
        self, carrera, administradora
    ):
        services.publicar_carreras(_carreras(carrera), admin=administradora)
        carrera.refresh_from_db()
        verificada = carrera.verificado_en

        cantidad = services.dar_de_baja_carreras(
            _carreras(carrera), admin=administradora
        )

        carrera.refresh_from_db()
        assert cantidad == 1
        assert carrera.estado == Carrera.Estado.DADA_DE_BAJA
        assert carrera.verificado_en == verificada

    def test_ignora_las_ya_dadas_de_baja(self, carrera, administradora):
        carrera.estado = Carrera.Estado.DADA_DE_BAJA
        carrera.save()

        assert services.dar_de_baja_carreras(
            _carreras(carrera), admin=administradora
        ) == 0
        assert not Auditoria.objects.exists()
