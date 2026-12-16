package ar.com.estuguia.ui.navigation

import org.junit.Assert.assertEquals
import org.junit.Test

class PestanasTest {

    private val publicas = listOf(Pestana.Inicio, Pestana.Buscar, Pestana.Test, Pestana.Comunidad)

    @Test
    fun `sin ser del equipo quedan las cuatro pestañas de siempre`() {
        assertEquals(publicas, pestanasVisibles(esEquipo = false))
    }

    @Test
    fun `el equipo ve Admin al final`() {
        assertEquals(publicas + Pestana.Admin, pestanasVisibles(esEquipo = true))
    }
}
