package ar.com.estuguia.ui.screens.carreras

import org.junit.Assert.assertEquals
import org.junit.Test

class FormatoCarreraTest {

    @Test
    fun duracionEnteraSinDecimales() = assertEquals("3 años", formatearDuracion("3.0"))

    @Test
    fun duracionConDecimalUsaComa() = assertEquals("2,5 años", formatearDuracion("2.5"))

    @Test
    fun duracionDeUnAnioEnSingular() = assertEquals("1 año", formatearDuracion("1.0"))

    @Test
    fun modalidadADistancia() = assertEquals("A distancia", nombreModalidad("a_distancia"))

    @Test
    fun ubicacionSinSedesDiceAConfirmar() = assertEquals("A confirmar", textoUbicacion(emptyList()))

    @Test
    fun ubicacionSeparaConPunto() =
        assertEquals("Morón · Balvanera", textoUbicacion(listOf("Morón", "Balvanera")))

    @Test
    fun modalidadesConNombreLegible() = assertEquals(
        "Presencial, A distancia",
        textoModalidad(listOf("presencial", "a_distancia")),
    )
}
