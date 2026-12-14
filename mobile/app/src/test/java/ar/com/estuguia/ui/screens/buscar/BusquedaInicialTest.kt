package ar.com.estuguia.ui.screens.buscar

import ar.com.estuguia.data.model.Busqueda
import ar.com.estuguia.ui.navigation.RutaBuscar
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BusquedaInicialTest {

    @Test
    fun preferenciasDelTestComoCasillas() {
        val busqueda = busquedaInicial(RutaBuscar(area = 3, turno = "noche", modalidad = "presencial"))
        assertEquals(3, busqueda.area)
        assertTrue(busqueda.estaMarcada(Busqueda.TURNO, "noche"))
        assertTrue(busqueda.estaMarcada(Busqueda.MODALIDAD, "presencial"))
    }

    @Test
    fun sinPreferencias() {
        val busqueda = busquedaInicial(RutaBuscar(texto = "enfermería"))
        assertEquals("enfermería", busqueda.texto)
        assertTrue(busqueda.seleccion.isEmpty())
    }
}
