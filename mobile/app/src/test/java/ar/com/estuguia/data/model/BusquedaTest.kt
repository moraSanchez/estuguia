package ar.com.estuguia.data.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BusquedaTest {

    @Test
    fun sinCasillasNiAreaNoHayFiltros() {
        assertFalse(Busqueda(texto = "enfermería", orden = "-nombre").hayFiltros)
        assertTrue(Busqueda(area = 3).hayFiltros)
    }

    @Test
    fun alternarMarcaYDesmarca() {
        val marcada = Busqueda().alternar(Busqueda.TURNO, "noche").alternar(Busqueda.TURNO, "mañana")
        assertEquals(listOf("mañana", "noche"), marcada.valores(Busqueda.TURNO))
        assertTrue(marcada.estaMarcada(Busqueda.TURNO, "noche"))
        assertTrue(marcada.hayFiltros)

        val desmarcada = marcada.alternar(Busqueda.TURNO, "noche").alternar(Busqueda.TURNO, "mañana")
        assertEquals(emptyList<String>(), desmarcada.valores(Busqueda.TURNO))
        assertFalse(desmarcada.hayFiltros)
        assertEquals(emptyMap<String, Set<String>>(), desmarcada.seleccion)
    }
}
