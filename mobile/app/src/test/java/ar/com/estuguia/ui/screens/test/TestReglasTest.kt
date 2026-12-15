package ar.com.estuguia.ui.screens.test

import ar.com.estuguia.data.model.Pregunta
import ar.com.estuguia.ui.theme.EstuColores
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** Reglas de `test.js` y de `views_test.py` que replica la app. */
class TestReglasTest {

    private val bloques = (0 until 24).map { Pregunta(it, "Pregunta $it") }.chunked(4)

    @Test
    fun porcentajeComoLaWeb() {
        // Math.round(((hechas + (ultimo ? 1 : 0)) / (total + 1)) * 100)
        assertEquals(40, porcentajeProgreso(10, 24, enUltimoPaso = false))
        assertEquals(100, porcentajeProgreso(24, 24, enUltimoPaso = true))
        assertEquals(12, porcentajeProgreso(3, 24, enUltimoPaso = false))
        assertEquals(0, porcentajeProgreso(0, 24, enUltimoPaso = false))
    }

    @Test
    fun textosDelPasoYLoQueFalta() {
        assertEquals("Bloque 1 de 6", textoPaso(0, 6))
        assertEquals("Bloque 6 de 6", textoPaso(5, 6))
        assertEquals("Último paso: contanos de vos", textoPaso(6, 6))
        assertEquals("", textoFaltan(0))
        assertEquals("Te falta 1 respuesta en este bloque", textoFaltan(1))
        assertEquals("Te faltan 3 respuestas en este bloque", textoFaltan(3))
    }

    @Test
    fun pendientesYBloqueIncompleto() {
        val respuestas = MutableList(24) { 3 }
        assertEquals(-1, primerBloqueIncompleto(bloques, respuestas))
        respuestas[9] = 0
        respuestas[10] = 0
        assertEquals(2, primerBloqueIncompleto(bloques, respuestas))
        assertEquals(2, pendientesDe(bloques[2], respuestas))
        assertEquals(0, pendientesDe(bloques[0], respuestas))
        assertEquals(9, siguienteSinResponder(bloques[2], respuestas))
        assertNull(siguienteSinResponder(bloques[0], respuestas))
    }

    @Test
    fun ejesDelRadarComoElSvgDeLaWeb() {
        val ejes = (0 until 6).map { puntoRadar(it, 1.0) }
        assertEquals(
            listOf(120.0 to 34.0, 194.5 to 77.0, 194.5 to 163.0, 120.0 to 206.0, 45.5 to 163.0, 45.5 to 77.0),
            ejes,
        )
        val etiquetas = (0 until 6).map { puntoRadar(it, 1.2) }
        assertEquals(120.0 to 16.8, etiquetas[0])
        assertEquals(209.4 to 68.4, etiquetas[1])
        assertEquals(30.6 to 68.4, etiquetas[5])
    }

    @Test
    fun poligonoDelPerfil() {
        val puntajes = mapOf("R" to 50, "I" to 75, "A" to 0, "S" to 100, "E" to 25, "C" to 60)
        assertEquals(
            listOf(120.0 to 77.0, 175.9 to 87.8, 120.0 to 120.0, 120.0 to 206.0, 101.4 to 130.8, 75.3 to 94.2),
            poligonoPerfil(puntajes),
        )
    }

    @Test
    fun coloresDeCadaLetra() {
        assertEquals(EstuColores.Amber500, coloresDimension("R").barra)
        assertEquals(EstuColores.Brand600, coloresDimension("I").barra)
        assertEquals(EstuColores.Rose600, coloresDimension("A").texto)
        assertEquals(EstuColores.Emerald50, coloresDimension("S").fondo)
        assertEquals(EstuColores.Indigo600, coloresDimension("E").barra)
        assertEquals(EstuColores.Slate700, coloresDimension("C").texto)
    }

    @Test
    fun enlacesAlBuscador() {
        assertEquals(EnlaceBuscar(4, "noche", null), enlaceBuscar(4, "noche", ""))
        assertEquals(EnlaceBuscar(4, null, "a_distancia"), enlaceBuscar(4, "", "a_distancia"))
        // Sin área, la web enlaza al buscador sin filtros.
        assertEquals(EnlaceBuscar(null, null, null), enlaceBuscar(null, "noche", "presencial"))
    }

    @Test
    fun leGustaConMayusculaYPunto() {
        assertEquals("Actividades prácticas.", conMayuscula("actividades prácticas"))
    }
}
