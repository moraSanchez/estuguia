package ar.com.estuguia.ui.screens.consultas

import kotlinx.serialization.SerializationException
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import retrofit2.HttpException
import retrofit2.Response
import java.io.IOException

class FallaConsultasTest {

    private fun http(codigo: Int, cuerpo: String = "") =
        HttpException(Response.error<Any>(codigo, cuerpo.toResponseBody()))

    @Test
    fun `sin respuesta del servidor es la conexion`() = assertNull(fallaDe(IOException("sin red")))

    @Test
    fun `a una cuenta de instituto le muestra el motivo del servidor`() {
        val motivo = "Las consultas de tu instituto se responden desde el panel institucional de la web."
        assertEquals(Falla(motivo, sinPermiso = true), fallaDe(http(403, """{"detail": "$motivo"}""")))
    }

    @Test
    fun `los otros errores no se confunden con la conexion`() {
        assertEquals(Falla("Tu sesión expiró. Volvé a iniciar sesión."), fallaDe(http(401)))
        assertEquals(Falla("El servidor tuvo un problema. Probá de nuevo más tarde."), fallaDe(http(500)))
        assertEquals(Falla("Ocurrió un error inesperado."), fallaDe(SerializationException("json")))
    }
}
