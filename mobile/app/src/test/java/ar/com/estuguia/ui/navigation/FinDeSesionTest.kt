package ar.com.estuguia.ui.navigation

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.data.repository.FinDeSesion
import ar.com.estuguia.ui.componentes.TipoMensaje
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotSame
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

class FinDeSesionTest {

    private class Pantalla : ViewModel() {
        var borrada = false
        override fun onCleared() {
            borrada = true
        }
    }

    private fun AlmacenNavegacion.pantalla(clave: Int): Pantalla =
        ViewModelProvider.create(de(clave), viewModelFactory { initializer { Pantalla() } })[Pantalla::class]

    @Test
    fun soloAvisaQueVencioSiNoLaCerroLaPersona() {
        assertEquals("Cerraste sesión.", avisoDeFin(FinDeSesion.Cerrada).texto)
        assertEquals(MENSAJE_SESION_VENCIDA, avisoDeFin(FinDeSesion.Vencida).texto)
        assertEquals(TipoMensaje.Aviso, avisoDeFin(FinDeSesion.Vencida).tipo)
    }

    @Test
    fun alTerminarLaSesionSeBorranSusPantallas() {
        val almacen = AlmacenNavegacion()
        val conSesion = almacen.pantalla(1)
        almacen.conservarSolo(1)
        assertFalse(conSesion.borrada)
        assertSame(conSesion, almacen.pantalla(1))

        val login = almacen.pantalla(0)
        almacen.conservarSolo(0)
        assertTrue(conSesion.borrada)
        assertFalse(login.borrada)
        assertNotSame(conSesion, almacen.pantalla(1))
    }
}
