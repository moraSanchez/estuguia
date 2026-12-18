package ar.com.estuguia.ui.screens.perfil

import org.junit.Assert.assertEquals
import org.junit.Test

/** Las cuentas de `perfil.js`: la imagen siempre cubre el círculo. */
class EncuadreFotoTest {

    // Foto apaisada de 2000 × 1000 en un círculo de 500 px.
    private val ancho = 2000
    private val alto = 1000
    private val lado = 500f

    @Test
    fun sinZoomSeRecortaElCuadradoDelCentro() {
        val region = regionEncuadre(Encuadre.inicial(ancho, alto), lado, ancho, alto)
        assertEquals(RegionFoto(izquierda = 500, arriba = 0, lado = 1000), region)
    }

    @Test
    fun conZoomElCuadradoSeAchica() {
        val region = regionEncuadre(Encuadre.inicial(ancho, alto).copy(zoom = 2f), lado, ancho, alto)
        assertEquals(RegionFoto(izquierda = 750, arriba = 250, lado = 500), region)
    }

    @Test
    fun elZoomQuedaEntreUnoYCuatro() {
        assertEquals(ZOOM_MAXIMO, limitarEncuadre(Encuadre(1000f, 500f, 9f), lado, ancho, alto).zoom)
        assertEquals(ZOOM_MINIMO, limitarEncuadre(Encuadre(1000f, 500f, 0.2f), lado, ancho, alto).zoom)
    }

    @Test
    fun arrastrarNoDejaHuecosFueraDeLaImagen() {
        // Arrastrar mucho a la derecha muestra el borde izquierdo de la foto.
        val movido = moverEncuadre(Encuadre.inicial(ancho, alto), dx = 5000f, dy = 0f, lado, ancho, alto)
        assertEquals(RegionFoto(izquierda = 0, arriba = 0, lado = 1000), regionEncuadre(movido, lado, ancho, alto))
        // Sin zoom no se puede mover en vertical: el alto entra justo.
        val vertical = moverEncuadre(Encuadre.inicial(ancho, alto), dx = 0f, dy = 300f, lado, ancho, alto)
        assertEquals(500f, vertical.centroY)
    }

    @Test
    fun arrastrarMueveSegunLaEscala() {
        // Con zoom 1, 500 px de pantalla son 1000 px de la foto: 50 px → 100.
        val movido = moverEncuadre(Encuadre.inicial(ancho, alto), dx = -50f, dy = 0f, lado, ancho, alto)
        assertEquals(1100f, movido.centroX)
    }
}
