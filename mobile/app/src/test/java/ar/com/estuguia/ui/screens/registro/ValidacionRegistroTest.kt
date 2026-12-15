package ar.com.estuguia.ui.screens.registro

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ValidacionRegistroTest {

    private val validos = DatosRegistro(
        nombre = "Ana",
        apellido = "Pérez",
        email = "ana@ejemplo.com",
        password = "unaClave2026",
        declaraMayor18 = true,
        aceptaTerminos = true,
    )

    @Test
    fun datosValidosNoTienenErrores() = assertTrue(validarRegistro(validos).isEmpty())

    @Test
    fun nombreCompletoUneNombreYApellido() =
        assertEquals("Ana Pérez", validos.copy(nombre = " Ana ", apellido = " Pérez ").nombreCompleto)

    @Test
    fun nombreYApellidoSonObligatorios() {
        val errores = validarRegistro(validos.copy(nombre = " ", apellido = ""))
        assertEquals(setOf(CampoRegistro.Nombre, CampoRegistro.Apellido), errores.keys)
    }

    @Test
    fun nombreCompletoNoSuperaElMaximo() {
        val errores = validarRegistro(validos.copy(nombre = "a".repeat(MAX_NOMBRE)))
        assertEquals(setOf(CampoRegistro.Nombre), errores.keys)
    }

    @Test
    fun correoInvalido() {
        listOf("ana", "ana@", "ana@ejemplo", "ana @ejemplo.com").forEach { email ->
            assertEquals(email, setOf(CampoRegistro.Email), validarRegistro(validos.copy(email = email)).keys)
        }
    }

    @Test
    fun correoConEspaciosAlrededorEsValido() =
        assertTrue(validarRegistro(validos.copy(email = "  ana@ejemplo.com ")).isEmpty())

    @Test
    fun contrasenaCorta() {
        val errores = validarRegistro(validos.copy(password = "abc123"))
        assertEquals(setOf(CampoRegistro.Password), errores.keys)
    }

    @Test
    fun contrasenaSoloNumeros() {
        val errores = validarRegistro(validos.copy(password = "12345678"))
        assertEquals(setOf(CampoRegistro.Password), errores.keys)
    }

    @Test
    fun declaracionesObligatorias() {
        val errores = validarRegistro(validos.copy(declaraMayor18 = false, aceptaTerminos = false))
        assertEquals(setOf(CampoRegistro.Mayor18, CampoRegistro.Terminos), errores.keys)
    }

    @Test
    fun clavesDeLaApiSeUbicanEnSuCampo() {
        assertEquals(CampoRegistro.Email, CampoRegistro.desdeClave("email"))
        assertEquals(CampoRegistro.Mayor18, CampoRegistro.desdeClave("declara_mayor_18"))
        assertEquals(null, CampoRegistro.desdeClave("non_field_errors"))
    }
}
