package ar.com.estuguia.ui.screens.acceso

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class AccesoReglasTest {

    private val pendiente = """
        {"detail": "Todavía no activaste tu cuenta. Abrí el enlace que te mandamos por correo o pedí uno nuevo.",
         "code": "cuenta_pendiente", "email": "ana@ejemplo.com"}
    """.trimIndent()

    @Test
    fun loginDeCuentaPendienteMuestraLaCajaConElCorreoDelServidor() {
        val error = leerErrorDeLogin(403, pendiente, "ANA@ejemplo.com ")!!
        assertEquals("ana@ejemplo.com", error.emailPendiente)
        assertTrue(error.mensaje.startsWith("Todavía no activaste tu cuenta."))
    }

    @Test
    fun loginDeCuentaPendienteSinCorreoUsaElIngresado() {
        val error = leerErrorDeLogin(403, """{"detail": "x", "code": "cuenta_pendiente"}""", " ANA@ejemplo.com ")!!
        assertEquals("ana@ejemplo.com", error.emailPendiente)
    }

    @Test
    fun loginConCredencialesInvalidasUsaElMensajeDeLaWeb() {
        val cuerpo = """{"detail": "El email o la contraseña no son válidos. Por favor, revisá los datos.", "code": "credenciales_invalidas"}"""
        assertEquals(ErrorDeIngreso(MENSAJE_LOGIN_INVALIDO), leerErrorDeLogin(401, cuerpo, "a@b.com"))
        // Sin cuerpo legible, el mismo texto.
        assertEquals(ErrorDeIngreso(MENSAJE_LOGIN_INVALIDO), leerErrorDeLogin(401, null, "a@b.com"))
        assertEquals(ErrorDeIngreso(MENSAJE_LOGIN_INVALIDO), leerErrorDeLogin(400, "{}", "a@b.com"))
    }

    @Test
    fun otrosErroresDelLoginVanAlMensajeGenerico() {
        assertNull(leerErrorDeLogin(429, """{"detail": "Demasiados"}""", "a@b.com"))
        assertNull(leerErrorDeLogin(500, null, "a@b.com"))
        assertNull(leerErrorDeLogin(403, """{"detail": "Otra cosa", "code": "otro"}""", "a@b.com"))
    }

    @Test
    fun registroPendienteSeReconocePorElCodigo() {
        assertTrue(esRegistroPendiente("""{"email": ["Ya empezaste el registro…"], "code": "cuenta_pendiente"}"""))
        assertFalse(esRegistroPendiente("""{"email": ["Este email ya está registrado. Iniciá sesión."]}"""))
        assertFalse(esRegistroPendiente(null))
    }

    @Test
    fun tituloDeLaCajaSegunLaPantalla() {
        assertEquals("Ya empezaste el registro con este correo.", tituloCuentaPendiente(enRegistro = true))
        assertEquals("Todavía no activaste tu cuenta.", tituloCuentaPendiente(enRegistro = false))
    }

    @Test
    fun botonDeReenvioConCuentaRegresiva() {
        assertEquals("Reenviar en 60 s", textoBotonReenvio(60))
        assertEquals("Reenviar en 1 s", textoBotonReenvio(1))
        assertEquals("Reenviar el correo de verificación", textoBotonReenvio(0))
        assertEquals("Reenviar el correo de verificación", textoBotonReenvio(-3))
    }

    @Test
    fun emailDeRecuperacionConLosMensajesDeDjango() {
        assertEquals("Este campo es requerido.", validarEmailRecuperacion("   "))
        assertEquals("Introduzca una dirección de correo electrónico válida.", validarEmailRecuperacion("ana@"))
        assertEquals("Introduzca una dirección de correo electrónico válida.", validarEmailRecuperacion("ana @x.com"))
        assertNull(validarEmailRecuperacion(" ana@ejemplo.com "))
    }

    @Test
    fun declaracionesDeGoogle() {
        assertTrue(validarDeclaraciones(declaraMayor18 = true, aceptaTerminos = true).ok)
        val faltan = validarDeclaraciones(declaraMayor18 = false, aceptaTerminos = false)
        assertFalse(faltan.ok)
        assertEquals("ESTUGUIA es solo para personas mayores de 18 años.", faltan.mayor18)
        assertEquals("Tenés que aceptar los Términos y Condiciones.", faltan.terminos)
        assertEquals(DeclaracionesFaltantes(terminos = MENSAJE_TERMINOS), validarDeclaraciones(true, false))
    }

    @Test
    fun avisoDeActivacionUsaLosValoresDelBackendPorDefecto() {
        val aviso = AvisoActivacion("ana@ejemplo.com")
        assertEquals(60, aviso.esperaSegundos)
        assertEquals(24, aviso.validezHoras)
    }
}
