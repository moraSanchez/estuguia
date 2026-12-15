package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.api.ErroresFilas
import ar.com.estuguia.data.api.parsearErroresDeFilas
import ar.com.estuguia.data.model.OpcionId
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class FilasCarreraReglasTest {

    private val guardada = FilaOferta(5, sede = 2, modalidad = "presencial", turnos = "Noche")
    private val otra = FilaOferta(6, sede = 3, modalidad = "a_distancia")
    private val originales = listOf(guardada, otra)

    @Test
    fun `solo se mandan las filas nuevas, cambiadas o a quitar`() {
        val nueva = FilaOferta(-1, sede = 4, modalidad = "presencial")
        val filas = listOf(guardada, otra.copy(quitar = true), nueva)
        assertEquals(listOf(otra.copy(quitar = true), nueva), filasCambiadas(filas, originales))
        assertEquals(
            Json.parseToJsonElement(
                """[{"id": 6, "quitar": true, "sede": 3, "modalidad": "a_distancia", "turnos": ""},
                    {"sede": 4, "modalidad": "presencial", "turnos": ""}]""",
            ),
            cuerpoDeFilas(filasCambiadas(filas, originales)),
        )
    }

    @Test
    fun `el formulario manda ofertas y periodos solo si cambiaron`() {
        val original = FormularioCarrera(ofertas = originales, periodos = listOf(FilaPeriodo(1, "2027")))
        assertFalse("ofertas" in original.aCambios(false, original))
        val cambiado = original.copy(periodos = original.periodos + FilaPeriodo(-1, " 2028 ", "2027-11-01"))
        val cuerpo = cambiado.aCambios(false, original)
        assertFalse("ofertas" in cuerpo)
        assertEquals(
            Json.parseToJsonElement(
                """[{"ciclo_lectivo": "2028", "fecha_inicio": "2027-11-01", "fecha_fin": ""}]""",
            ),
            cuerpo["periodos"],
        )
    }

    @Test
    fun `agregar, cambiar y descartar filas`() {
        assertEquals(-1, claveNueva(originales))
        val nueva = FilaOferta(-1, sede = 4)
        val conNueva = conFila(originales, nueva)
        assertEquals(originales + nueva, conNueva)
        assertEquals(-2, claveNueva(conNueva))
        assertEquals(listOf(guardada.copy(turnos = ""), otra), conFila(originales, guardada.copy(turnos = "")))
        // Una nueva sin datos no se agrega; una guardada vacía sí se manda, para ver sus errores.
        assertEquals(originales, conFila(conNueva, FilaOferta(-1, turnos = " ")))
        assertEquals(listOf(FilaOferta(5), otra), conFila(originales, FilaOferta(5)))
    }

    @Test
    fun `los errores del 400 van a la fila que se mando`() {
        val cuerpo = """{"titulo": ["x"], "ofertas": {"non_field_errors": ["General."],
            "filas": [{}, {"sede": ["Falta."], "non_field_errors": ["Otro."]}]}}"""
        val errores = parsearErroresDeFilas(cuerpo, "ofertas")
        assertEquals(
            ErroresFilas("General.", listOf(emptyMap(), mapOf("sede" to "Falta.", "non_field_errors" to "Otro."))),
            errores,
        )
        assertNull(parsearErroresDeFilas(cuerpo, "periodos"))
        assertNull(parsearErroresDeFilas("no es json", "ofertas"))
        val lista = ErroresLista.de(errores, listOf(guardada, FilaOferta(-1)))
        assertEquals(setOf(-1), lista.filas.keys)
        assertEquals("Otro.", errorDeFila(lista.filas.getValue(-1), FilaOferta(-1)))
        assertFalse(ErroresLista.de(null, emptyList()).hay)
    }

    @Test
    fun `al corregir una fila solo se borran sus errores corregidos`() {
        val errores = ErroresLista(
            "General.",
            mapOf(5 to mapOf("sede" to "a", "turnos" to "b", "id" to "c"), 6 to mapOf("sede" to "d")),
        )
        assertEquals(errores, errores.trasCambio(originales, originales))
        assertEquals(
            ErroresLista(null, mapOf(5 to mapOf("sede" to "a"), 6 to mapOf("sede" to "d"))),
            errores.trasCambio(originales, listOf(guardada.copy(turnos = "Tarde"), otra)),
        )
        val quitadas = errores.trasCambio(originales, listOf(guardada.copy(quitar = true)))
        assertFalse(quitadas.hay)
        assertTrue(errores.hay)
    }

    @Test
    fun `la tarjeta dice de que campo es cada error`() = assertEquals(
        "Fecha fin: Falta.\nYa no existe.",
        erroresConCampo(mapOf("fecha_fin" to "Falta.", "id" to "Ya no existe.")),
    )

    @Test
    fun `textos de las filas`() {
        val sedes = listOf(OpcionId(2, "Corrientes 1 (Palermo)"))
        assertEquals("Corrientes 1 (Palermo)", textoSede(guardada, sedes))
        assertEquals("Sin sede", textoSede(FilaOferta(-1), sedes))
        assertEquals("Del 01/11/2026 al sin fecha", textoPeriodo(FilaPeriodo(1, "2027", "2026-11-01")))
    }
}
