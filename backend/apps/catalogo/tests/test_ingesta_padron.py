"""Pruebas de la lectura y el filtrado del padrón oficial."""
import pytest

from apps.catalogo.ingesta.normalizacion import (
    dominio_institucional,
    extraer_emails,
    formato_titulo,
    limpiar_telefono,
    normalizar_nombre,
)
from apps.catalogo.ingesta.padron import (
    PadronInvalido,
    filtrar_superior,
    leer_padron,
)

from .padron_falso import escribir_csv, escribir_xlsx


@pytest.fixture(params=["xlsx", "csv"])
def archivo_padron(request, tmp_path):
    if request.param == "xlsx":
        return escribir_xlsx(tmp_path / "padron.xlsx")
    return escribir_csv(tmp_path / "padron.csv")


class LecturaTests:
    def test_lee_todas_las_filas(self, archivo_padron):
        filas = list(leer_padron(archivo_padron))
        assert len(filas) == 8
        primera = filas[0]
        assert primera.cueanexo == "020002600"
        assert primera.cue == "0200026"
        assert primera.anexo == "00"
        assert primera.es_caba and primera.snu
        assert primera.mail == "info@ceiac.edu.ar"

    def test_usa_la_primera_columna_si_el_encabezado_se_repite(
        self, archivo_padron
    ):
        filas = {f.nombre: f for f in leer_padron(archivo_padron)}
        assert filas["INSTITUTO SUPERIOR DE FORMACION DOCENTE N 45"].snu_inet

    def test_sin_extension_detecta_xlsx(self, tmp_path):
        ruta = escribir_xlsx(tmp_path / "descarga")
        assert len(list(leer_padron(ruta))) == 8

    def test_archivo_sin_encabezados(self, tmp_path):
        ruta = tmp_path / "otro.csv"
        ruta.write_text("a;b;c\n1;2;3\n", encoding="utf-8")
        with pytest.raises(PadronInvalido):
            list(leer_padron(ruta))

    def test_cueanexo_numerico_recupera_el_cero(self, tmp_path):
        from .padron_falso import fila
        ruta = escribir_csv(tmp_path / "p.csv", [fila(
            "Ciudad de Buenos Aires", "Estatal", "Comuna 1",
            "CIUDAD DE BUENOS AIRES", "20002600", "INSTITUTO",
        )])
        assert next(leer_padron(ruta)).cueanexo == "020002600"


class FiltroTests:
    def _nombres(self, archivo, **kwargs):
        return {f.cueanexo for f in filtrar_superior(
            leer_padron(archivo), **kwargs
        )}

    def test_caba_gba_por_defecto(self, archivo_padron):
        assert self._nombres(archivo_padron) == {
            "020002600", "020002601", "060123400", "069000500",
        }

    def test_toda_la_provincia(self, archivo_padron):
        assert "060555500" in self._nombres(
            archivo_padron, alcance="caba-pba"
        )

    def test_cursos_solo_si_se_piden(self, archivo_padron):
        assert "060777700" not in self._nombres(archivo_padron)
        assert "060777700" in self._nombres(
            archivo_padron, incluir_cursos=True
        )

    def test_alcance_invalido(self, archivo_padron):
        with pytest.raises(ValueError):
            list(filtrar_superior(leer_padron(archivo_padron), "todo"))


class NormalizacionTests:
    def test_formato_titulo(self):
        assert formato_titulo("INSTITUTO SUPERIOR DE FORMACION DOCENTE "
                              "N 45") == (
            "Instituto Superior de Formacion Docente N 45"
        )
        assert formato_titulo("IFTS N° 18") == "IFTS N° 18"

    def test_normalizar_nombre_de_carrera(self):
        assert normalizar_nombre(
            "Tecnicatura en SEGURIDAD E HIGIENE EN EL TRABAJO"
        ) == "Tecnicatura en Seguridad e Higiene en el Trabajo"
        assert normalizar_nombre("Profesorado de Inglés") == (
            "Profesorado de Inglés"
        )

    def test_emails(self):
        assert extraer_emails(
            "A@X.EDU.AR /   b@gmail.com; a@x.edu.ar"
        ) == ["a@x.edu.ar", "b@gmail.com"]

    @pytest.mark.parametrize("email, dominio", [
        ("info@ceiac.edu.ar", "ceiac.edu.ar"),
        ("x@gmail.com", None),
        ("isfd45@abc.gob.ar", None),
        ("dep@bue.edu.ar", None),
        ("", None),
    ])
    def test_dominio_institucional(self, email, dominio):
        assert dominio_institucional(email) == dominio

    @pytest.mark.parametrize("telefono, esperado", [
        ("0 0", ""),
        ("", ""),
        ("011 4444-5555", "011 4444-5555"),
    ])
    def test_telefono(self, telefono, esperado):
        assert limpiar_telefono(telefono) == esperado
