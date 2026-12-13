package ar.com.estuguia.ui.screens.favoritos

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FavoritosTest {

    @Test
    fun mensajesComoLaWeb() {
        assertEquals("Quitaste «Enfermería» de tus favoritos.", avisoQuitado("Enfermería").texto)
        assertTrue(avisoRevocado(true).texto.startsWith("Revocaste el permiso: no vamos a compartir más"))
        assertEquals("Ese permiso ya estaba revocado.", avisoRevocado(false).texto)
    }
}
