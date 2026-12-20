package ar.com.estuguia.ui.screens.comunidad

import ar.com.estuguia.data.repository.FiltrosComunidad
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class BuscadorComunidadTest {

    private val buscando = FiltrosComunidad(texto = "enfermeria", categoria = "cursada", orden = "votadas")

    @Test
    fun `borrar todo quita la busqueda y conserva categoria y orden`() {
        val esperados = FiltrosComunidad(texto = "", categoria = "cursada", orden = "votadas")
        assertEquals(esperados, filtrosAlEscribir("", buscando))
        // Algunos teclados dejan un espacio al borrar de golpe.
        assertEquals(esperados, filtrosAlEscribir(" ", buscando))
    }

    @Test
    fun `escribir no busca hasta tocar Buscar`() {
        assertNull(filtrosAlEscribir("enfermeri", buscando))
        assertNull(filtrosAlEscribir("pro", FiltrosComunidad()))
    }

    @Test
    fun `sin busqueda aplicada no vuelve a pedir la lista`() {
        assertNull(filtrosAlEscribir("", FiltrosComunidad(categoria = "cursada")))
    }
}
