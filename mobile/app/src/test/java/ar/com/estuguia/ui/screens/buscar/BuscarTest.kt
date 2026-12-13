package ar.com.estuguia.ui.screens.buscar

import ar.com.estuguia.data.model.AreaEstudio
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.InstitutoResumen
import ar.com.estuguia.data.model.Ubicacion
import org.junit.Assert.assertEquals
import org.junit.Test

class BuscarTest {

    private fun carrera(id: Int, instituto: Int, localidad: String = "Morón") = CarreraLista(
        id = id,
        nombre = "Carrera $id",
        titulo = "Técnico",
        duracionAnios = "3.0",
        area = AreaEstudio(1, "Salud", "S"),
        instituto = InstitutoResumen(instituto, "Instituto $instituto", "estatal", "Estatal"),
        modalidades = listOf("presencial"),
        localidades = listOf(localidad),
        ubicacion = Ubicacion(localidad, "Morón"),
        pendienteDeActualizacion = false,
    )

    @Test
    fun agrupaPorInstitutoEnElOrdenDeLlegada() {
        val grupos = agruparPorInstituto(listOf(carrera(1, 7), carrera(2, 3), carrera(3, 7, "Castelar")))
        assertEquals(listOf(7, 3), grupos.map { it.instituto.id })
        assertEquals(listOf(1, 3), grupos.first().carreras.map { it.id })
        // La ubicación del encabezado es la de la primera carrera.
        assertEquals("Morón", grupos.first().ubicacion?.localidad)
    }

    @Test
    fun paginasDeDoce() {
        assertEquals(1, cantidadPaginas(0))
        assertEquals(1, cantidadPaginas(12))
        assertEquals(2, cantidadPaginas(13))
        assertEquals(3, cantidadPaginas(36))
    }
}
