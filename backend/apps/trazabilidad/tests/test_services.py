"""Pruebas del registro de auditoría (RF15)."""
import json
from decimal import Decimal

import pytest

from apps.trazabilidad.models import Auditoria
from apps.trazabilidad.services import (
    CAMPO_BAJA,
    instantanea,
    instantanea_desde_db,
    registrar_baja,
    registrar_cambios,
)

pytestmark = pytest.mark.django_db


class InstantaneaTests:
    def test_claves_foraneas_legibles(self, carrera, fuente):
        valores = instantanea(carrera)
        assert valores["fuente"] == f"{fuente} (#{fuente.pk})"
        assert valores["nombre"] == "Analista de Sistemas"

    def test_decimal_normalizado(self, carrera):
        carrera.duracion_anios = Decimal("3")
        assert instantanea(carrera)["duracion_anios"] == "3.0"

    def test_vacios_son_none(self, instituto):
        valores = instantanea(instituto)
        assert valores["cue"] is None
        assert valores["redes_sociales"] is None

    def test_desde_db_ignora_cambios_en_memoria(self, carrera):
        carrera.nombre = "Otro nombre"
        assert instantanea_desde_db(carrera)["nombre"] == (
            "Analista de Sistemas"
        )

    def test_desde_db_sin_pk(self, instituto):
        instituto.pk = None
        assert instantanea_desde_db(instituto) == {}


class RegistrarCambiosTests:
    def test_alta_registra_campos_con_valor(
        self, carrera, administradora, fuente
    ):
        registros = registrar_cambios(
            carrera, {}, admin=administradora, fuente=fuente
        )
        campos = {r.campo for r in registros}
        assert {"nombre", "titulo", "fuente", "estado"} <= campos
        assert "requisitos" not in campos  # vacío: no se registra
        assert all(r.valor_anterior is None for r in registros)
        assert all(r.admin == administradora for r in registros)
        assert all(r.fuente == fuente for r in registros)

    def test_modificacion_registra_solo_lo_que_cambio(
        self, carrera, administradora, fuente
    ):
        anteriores = instantanea_desde_db(carrera)
        carrera.nombre = "Analista Programador"
        carrera.duracion_anios = Decimal("3")  # mismo valor que 3.0
        carrera.save()

        registros = registrar_cambios(
            carrera, anteriores, admin=administradora, fuente=fuente
        )

        assert len(registros) == 1
        registro = Auditoria.objects.get()
        assert registro.entidad == "catalogo.Carrera"
        assert registro.entidad_id == carrera.pk
        assert registro.campo == "nombre"
        assert registro.valor_anterior == "Analista de Sistemas"
        assert registro.valor_nuevo == "Analista Programador"

    def test_sin_cambios_no_registra(self, carrera, administradora):
        anteriores = instantanea_desde_db(carrera)
        assert registrar_cambios(
            carrera, anteriores, admin=administradora
        ) == []

    def test_fuente_invalida(self, carrera, administradora):
        with pytest.raises(TypeError):
            registrar_cambios(
                carrera, {}, admin=administradora, fuente="sitio web"
            )


class RegistrarBajaTests:
    def test_guarda_todos_los_valores(self, sede, administradora, fuente):
        registro = registrar_baja(sede, admin=administradora, fuente=fuente)
        assert registro.campo == CAMPO_BAJA
        assert registro.entidad == "catalogo.Sede"
        assert registro.valor_nuevo is None
        valores = json.loads(registro.valor_anterior)
        assert valores["direccion"] == "Av. Siempre Viva 123"
