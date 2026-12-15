package ar.com.estuguia.ui.navigation

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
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

    @Test
    fun `al ingresar el equipo va a Admin salvo que venga de otra pagina`() {
        assertTrue(vaAlPanelAlIngresar(esEquipo = true, vieneDeOtraPagina = false))
        assertFalse(vaAlPanelAlIngresar(esEquipo = true, vieneDeOtraPagina = true))
    }

    @Test
    fun `una estudiante nunca va a Admin`() {
        assertFalse(vaAlPanelAlIngresar(esEquipo = false, vieneDeOtraPagina = false))
        assertFalse(vaAlPanelAlIngresar(esEquipo = false, vieneDeOtraPagina = true))
    }
}
