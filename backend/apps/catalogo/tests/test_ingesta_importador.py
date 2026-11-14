"""Pruebas de la importación del padrón y del comando importar_padron_cue."""
from datetime import date
from io import StringIO

import pytest

from django.core.management import CommandError, call_command

from apps.catalogo.ingesta.importador import importar_padron
from apps.catalogo.ingesta.padron import filtrar_superior, leer_padron
from apps.catalogo.models import Instituto, Localidad, Sede
from apps.trazabilidad.models import Auditoria, FuenteDato

from .padron_falso import escribir_xlsx

pytestmark = pytest.mark.django_db

FECHA = date(2026, 11, 14)


@pytest.fixture
def filas(tmp_path):
    ruta = escribir_xlsx(tmp_path / "padron.xlsx")
    return list(filtrar_superior(leer_padron(ruta)))


def _importar(filas, **kwargs):
    return importar_padron(
        filas, documento="padron.xlsx", fecha_obtencion=FECHA, **kwargs
    )


class ImportacionTests:
    def test_crea_institutos_sedes_y_localidades(self, filas):
        resumen = _importar(filas)

        assert resumen.institutos_creados == 3
        assert resumen.sedes_creadas == 4
        instituto = Instituto.objects.get(cue="0200026")
        assert instituto.nombre == "Centro de Estudios para la Comunicacion"
        assert instituto.gestion == Instituto.Gestion.PRIVADA
        assert instituto.email_contacto == "info@ceiac.edu.ar"
        assert instituto.sitio_web == ""
        assert instituto.verificado_en is None  # lo verifica el equipo
        assert set(instituto.sedes.values_list("cueanexo", flat=True)) == {
            "020002600", "020002601",
        }

    def test_localidades(self, filas):
        _importar(filas)
        caba = Sede.objects.get(cueanexo="020002600").localidad
        assert (caba.nombre, caba.partido, caba.provincia) == (
            "Ciudad de Buenos Aires", "Comuna 13",
            "Ciudad Autónoma de Buenos Aires",
        )
        # "DESCONOCIDO" en el padrón: se usa el partido.
        ezeiza = Sede.objects.get(cueanexo="069000500").localidad
        assert (ezeiza.nombre, ezeiza.partido) == ("Ezeiza", "Ezeiza")

    def test_limpia_telefonos_invalidos(self, filas):
        _importar(filas)
        assert Instituto.objects.get(cue="0601234").telefono == ""

    def test_no_duplica_al_reimportar(self, filas):
        _importar(filas)
        resumen = _importar(filas)
        assert resumen.institutos_creados == 0
        assert resumen.sedes_creadas == 0
        assert Instituto.objects.count() == 3
        assert Sede.objects.count() == 4
        assert Localidad.objects.count() == 4

    def test_no_pisa_datos_cargados_por_el_equipo(self, filas):
        _importar(filas)
        instituto = Instituto.objects.get(cue="0200026")
        instituto.nombre = "CEIAC"
        instituto.email_contacto = "admision@ceiac.edu.ar"
        instituto.telefono = ""
        instituto.save()

        resumen = _importar(filas)

        instituto.refresh_from_db()
        assert instituto.nombre == "CEIAC"
        assert instituto.email_contacto == "admision@ceiac.edu.ar"
        assert instituto.telefono == "011 4444-5555"  # estaba vacío
        assert resumen.institutos_completados == 1

    def test_inferir_web_desde_el_correo(self, filas):
        _importar(filas, inferir_web=True)
        assert Instituto.objects.get(cue="0200026").sitio_web == (
            "https://ceiac.edu.ar"
        )
        # Correo de abc.gob.ar: no es el sitio del instituto.
        assert Instituto.objects.get(cue="0601234").sitio_web == ""

    def test_auditoria_con_la_fuente_del_padron(self, filas):
        _importar(filas)
        fuente = FuenteDato.objects.get()
        assert fuente.tipo == FuenteDato.Tipo.DATOS_ABIERTOS
        assert fuente.fecha_obtencion == FECHA
        registros = Auditoria.objects.filter(entidad="catalogo.Instituto")
        assert registros.exists()
        assert all(r.fuente == fuente for r in registros)
        assert all(r.admin is None for r in registros)
        assert Auditoria.objects.filter(
            entidad="catalogo.Sede", campo="cueanexo"
        ).count() == 4

    def test_simulacion_no_guarda_nada(self, filas):
        resumen = _importar(filas, simular=True)
        assert resumen.institutos_creados == 3
        assert not Instituto.objects.exists()
        assert not FuenteDato.objects.exists()
        assert not Auditoria.objects.exists()


class ComandoTests:
    def test_comando(self, tmp_path):
        ruta = escribir_xlsx(tmp_path / "padron.xlsx")
        salida = StringIO()
        call_command("importar_padron_cue", str(ruta), "--fecha",
                     "2026-09-07", stdout=salida)
        texto = salida.getvalue()
        assert "4 sedes de 3 institutos" in texto
        assert Instituto.objects.count() == 3
        assert FuenteDato.objects.get().fecha_obtencion == date(2026, 9, 7)

    def test_comando_simular(self, tmp_path):
        ruta = escribir_xlsx(tmp_path / "padron.xlsx")
        salida = StringIO()
        call_command("importar_padron_cue", str(ruta), "--simular",
                     "--alcance", "caba-pba", stdout=salida)
        assert "5 sedes de 4 institutos" in salida.getvalue()
        assert "Simulación" in salida.getvalue()
        assert not Instituto.objects.exists()

    def test_archivo_inexistente(self, tmp_path):
        with pytest.raises(CommandError):
            call_command("importar_padron_cue", str(tmp_path / "no.xlsx"))
