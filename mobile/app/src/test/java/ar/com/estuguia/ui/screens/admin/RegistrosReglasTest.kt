package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.ConvenioEditor
import ar.com.estuguia.data.model.InstitutoEditor
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.LocalDate

class RegistrosReglasTest {

    private val json = Json { ignoreUnknownKeys = true }

    private val instituto = json.decodeFromString<InstitutoEditor>(
        """
        {"id": 4, "nombre": "Uno", "cue": "0200001", "gestion": "privada", "sitio_web": "",
         "email_contacto": "", "telefono": "1111", "redes_sociales": {"instagram": "https://instagram.com/uno"},
         "convenio_activo": false, "verificado_en": "2027-03-05T03:00:00Z", "puede_editar": true,
         "sedes": [{"id": 7, "direccion": "Calle 1", "localidad": 2, "lat": "-34.603722", "lng": null,
                    "cueanexo": null, "cantidad_carreras": 2}]}
        """,
    )
    private val hoy: LocalDate = LocalDate.of(2027, 3, 10)
    private val original = FormularioRegistro.de(instituto, hoy)

    private fun cuerpo(texto: String) = json.parseToJsonElement(texto) as JsonObject

    @Test
    fun `se manda solo lo que cambia y la fuente`() {
        val editado = original.con(Campo.TELEFONO, " 2222 ").con(Campo.CONVENIO_ACTIVO, "true").con(Campo.FUENTE, "9")
        assertEquals(
            cuerpo(
                """
                {"telefono": "2222", "convenio_activo": true, "fuente": 9, "nueva_fuente_tipo": "",
                 "nueva_fuente_url": "", "nueva_fuente_fecha": "2027-03-10"}
                """,
            ),
            editado.aCambios(original),
        )
    }

    @Test
    fun `las sedes van solo si cambian`() {
        val sede = original.sedes.single()
        val editado = original.copy(sedes = listOf(sede.copy(lng = "-58,38"), FilaSede(-1, direccion = "Calle 2")))
        assertEquals(
            json.parseToJsonElement(
                """
                [{"id": 7, "direccion": "Calle 1", "localidad": 2, "lat": "-34.603722", "lng": "-58.38",
                  "cueanexo": ""},
                 {"direccion": "Calle 2", "localidad": null, "lat": "", "lng": "", "cueanexo": ""}]
                """,
            ),
            editado.aCambios(original)["sedes"],
        )
        assertNull(original.aCambios(original)["sedes"])
    }

    @Test
    fun `la fecha de verificacion es la de Argentina`() = assertEquals("2027-03-05", original[Campo.VERIFICADO])

    @Test
    fun `un convenio nuevo arranca como en el admin y no manda fuente`() {
        val nuevo = FormularioRegistro.de(null as ConvenioEditor?)
        assertEquals(listOf("vigente", "basico", "activa"),
            listOf(Campo.ESTADO, Campo.PLAN, Campo.ESTADO_SUSCRIPCION).map { nuevo[it] })
        assertEquals(cuerpo("""{"instituto": 4}"""), nuevo.con(Campo.INSTITUTO, "4").aCambios(nuevo))
    }

    @Test
    fun `redes sociales de a una por linea`() {
        assertEquals("instagram: https://instagram.com/uno", original[Campo.REDES])
        assertEquals(instituto.redesSociales, redesDesdeTexto(original[Campo.REDES] + "\n\n"))
        assertEquals(JsonObject(emptyMap()), redesDesdeTexto(""))
        assertNull(redesDesdeTexto("https://instagram.com/uno"))
        assertNull(redesDesdeTexto("instagram"))
        assertEquals(
            mapOf(Campo.REDES to REDES_MAL_ESCRITAS),
            erroresLocales(original.con(Campo.REDES, "instagram")),
        )
    }

    @Test
    fun `los errores que no son de un campo van arriba`() = assertEquals(
        mapOf("cue" to "Repetido") to "Otro error",
        erroresDelRegistro(mapOf("cue" to "Repetido", "non_field_errors" to "Otro error"), original),
    )

    @Test
    fun `detalle de una sede`() {
        val sede = original.sedes.single()
        val localidades = listOf<Pair<Int?, String>>(null to SIN_LOCALIDAD, 2 to "Palermo")
        assertEquals("Palermo · 2 carreras", detalleSede(sede, localidades))
        assertEquals("Palermo · 2 carreras pierden esta sede", detalleSede(sede.copy(quitar = true), localidades))
        assertEquals("Sin localidad", detalleSede(FilaSede(-1), localidades))
    }

    @Test
    fun `una carrera nueva manda instituto, nombre y fuente`() {
        val nueva = FormularioRegistro.carreraNueva(hoy)
        assertEquals(
            cuerpo(
                """
                {"instituto": 4, "nombre": "Enfermería", "fuente": 9, "nueva_fuente_tipo": "",
                 "nueva_fuente_url": "", "nueva_fuente_fecha": "2027-03-10"}
                """,
            ),
            nueva.con(Campo.INSTITUTO, "4").con(Campo.NOMBRE, " Enfermería ").con(Campo.FUENTE, "9").aCambios(nueva),
        )
    }

    @Test
    fun `los filtros vacios no se mandan`() = assertEquals(
        mapOf("gestion" to "estatal", "page" to "1"),
        FiltrosRegistros(valores = mapOf("gestion" to "estatal", "convenio" to "")).consulta(),
    )
}
