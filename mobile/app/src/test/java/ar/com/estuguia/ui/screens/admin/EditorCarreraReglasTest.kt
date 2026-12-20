package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.api.parsearErroresDeCampo
import ar.com.estuguia.data.model.CarreraGuardada
import ar.com.estuguia.data.model.OpcionesEditor
import ar.com.estuguia.ui.componentes.filtrarOpciones
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class EditorCarreraReglasTest {

    private val json = Json { ignoreUnknownKeys = true }

    private val borrador = json.decodeFromString<CarreraGuardada>(
        """
        {"mensaje": "Cambios guardados y auditados.", "carrera":
          {"id": 4, "instituto": "Da Vinci", "nombre": "Enfermería", "titulo": "", "area": null,
           "duracion_anios": "2.5", "requisitos": "",
           "fuente": {"id": 9, "etiqueta": "Datos abiertos oficiales: Padrón", "url_o_documento": "Padrón"},
           "estado": "borrador", "estado_nombre": "Borrador (sin publicar)", "verificado_en": null,
           "faltan": ["área de estudio", "título"],
           "sedes": [{"id": 2, "etiqueta": "Corrientes 1 (Palermo)"}],
           "ofertas": [{"id": 7, "sede": 2, "modalidad": "presencial", "turnos": "Noche"}],
           "periodos": [{"id": 8, "ciclo_lectivo": 2027, "fecha_inicio": "2026-11-01",
                         "fecha_fin": "2027-03-01"}]}}
        """,
    ).carrera
    private val publicada = borrador.copy(estado = "publicada", area = 2, faltan = emptyList())
    private val formulario = FormularioCarrera.de(borrador, hoy = LocalDate.of(2027, 3, 5))

    @Test
    fun `el formulario arranca con lo guardado y la fecha de hoy`() = assertEquals(
        FormularioCarrera(
            nombre = "Enfermería", duracion = "2,5", fuente = 9, nuevaFuenteFecha = "2027-03-05",
            ofertas = listOf(FilaOferta(7, 2, "presencial", "Noche")),
            periodos = listOf(FilaPeriodo(8, "2027", "2026-11-01", "2027-03-01")),
        ),
        formulario,
    )

    @Test
    fun `manda todos los datos, tambien los vacios`() {
        val cuerpo = formulario.aCambios(publicar = true, original = formulario)
        assertEquals(CampoCarrera.entries.map { it.clave }.toSet() + "publicar", cuerpo.keys)
        assertEquals(JsonNull, cuerpo["area"])
        assertEquals(JsonPrimitive(""), cuerpo["titulo"])
        assertEquals(JsonPrimitive("2.5"), cuerpo["duracion_anios"])
        assertEquals(JsonPrimitive(9), cuerpo["fuente"])
        assertEquals(JsonPrimitive(true), cuerpo["publicar"])
    }

    @Test
    fun `al corregir un campo solo se borra su error`() {
        assertEquals(setOf(CampoCarrera.Area), camposDistintos(formulario, formulario.copy(area = 2)))
        assertEquals(emptySet<CampoCarrera>(), camposDistintos(formulario, formulario.copy()))
    }

    @Test
    fun `los errores del servidor van a su campo`() {
        val (porCampo, general) = erroresDelEditor(
            parsearErroresDeCampo("""{"area": ["Elegí el área para publicarla."], "non_field_errors": ["Otro."]}"""),
        )
        assertEquals(mapOf(CampoCarrera.Area to "Elegí el área para publicarla."), porCampo)
        assertEquals("Otro.", general)
        assertNull(erroresDelEditor(mapOf("titulo" to "x")).second)
    }

    @Test
    fun `un error en la fuente nueva la despliega`() {
        assertTrue(abreFuenteNueva(setOf(CampoCarrera.Nombre, CampoCarrera.NuevaFuenteUrl)))
        assertFalse(abreFuenteNueva(setOf(CampoCarrera.Fuente)))
    }

    @Test
    fun `aviso de lo que falta`() {
        assertEquals(
            "Para publicarla falta: área de estudio, título. Completalo abajo y tocá «Guardar y publicar».",
            textoFaltan(borrador),
        )
        assertNull(textoFaltan(publicada))
    }

    @Test
    fun `textos de los botones`() {
        assertEquals("Guardar y publicar", textoPublicar(borrador))
        assertEquals("Guardar y publicar", textoPublicar(borrador.copy(estado = "dada_de_baja")))
        assertEquals("Guardar y marcar verificada hoy", textoPublicar(publicada))
        assertEquals(
            "¿Dar de baja «Enfermería»? Deja de mostrarse en el sitio (no se borra).", textoConfirmarBaja(borrador),
        )
    }

    @Test
    fun `buscar una fuente sin acentos y por palabras`() {
        val opciones = json.decodeFromString<OpcionesEditor>(
            """{"areas": [], "tipos_fuente": [{"valor": "datos_abiertos", "etiqueta": "Datos abiertos"}], "modalidades": [],
                "institutos": [],
                "fuentes": [{"id": 1, "etiqueta": "Datos abiertos: Padrón 2027"},
                            {"id": 2, "etiqueta": "Sitio web: https://x.edu.ar"}]}""",
        ).fuentes.map { it.id to it.etiqueta }
        assertEquals(listOf(1), filtrarOpciones(opciones, "padron datos").map { it.first })
        assertEquals(2, filtrarOpciones(opciones, "  ").size)
        assertTrue(filtrarOpciones(opciones, "zzz").isEmpty())
    }
}
