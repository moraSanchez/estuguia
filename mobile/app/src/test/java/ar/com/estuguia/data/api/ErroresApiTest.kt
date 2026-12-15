package ar.com.estuguia.data.api

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ErroresApiTest {

    @Test
    fun soloUnRechazoDelTokenCierraLaSesion() {
        assertEquals(listOf(400, 401), listOf(400, 401, 429, 500, 503).filter(::rechazaLaSesion))
    }

    @Test
    fun erroresPorCampoDeDrf() {
        val cuerpo = """
            {"email": ["Ya existe una cuenta con este correo."],
             "password": ["Esta contraseña es muy común.", "Es totalmente numérica."]}
        """.trimIndent()
        assertEquals(
            mapOf(
                "email" to "Ya existe una cuenta con este correo.",
                "password" to "Esta contraseña es muy común. Es totalmente numérica.",
            ),
            parsearErroresDeCampo(cuerpo),
        )
    }

    @Test
    fun detailSinCode() = assertEquals(
        mapOf("detail" to "El token no es válido o ya venció."),
        parsearErroresDeCampo("""{"detail": "El token no es válido o ya venció.", "code": "token_invalido"}"""),
    )

    @Test
    fun cuerpoVacioOInvalido() {
        assertTrue(parsearErroresDeCampo(null).isEmpty())
        assertTrue(parsearErroresDeCampo("").isEmpty())
        assertTrue(parsearErroresDeCampo("<html>Bad Request</html>").isEmpty())
        assertTrue(parsearErroresDeCampo("""["no es un objeto"]""").isEmpty())
    }

    @Test
    fun codigoDelError() {
        assertEquals(
            "faltan_respuestas",
            parsearCodigoDeError("""{"detail": "Faltan respuestas: completá todo el test.", "code": "faltan_respuestas"}"""),
        )
        assertEquals(null, parsearCodigoDeError("""{"detail": "Sin código."}"""))
        assertEquals(null, parsearCodigoDeError("<html></html>"))
        assertEquals(null, parsearCodigoDeError(null))
    }

    @Test
    fun detalleYTextoDeUnaClave() {
        val cuerpo = """{"detail": "Todavía no activaste tu cuenta.", "code": "cuenta_pendiente", "email": "ana@ejemplo.com"}"""
        assertEquals("Todavía no activaste tu cuenta.", parsearDetalleDeError(cuerpo))
        assertEquals("ana@ejemplo.com", parsearTextoDeError(cuerpo, "email"))
        assertEquals("Uno. Dos.", parsearTextoDeError("""{"email": ["Uno.", "Dos."]}""", "email"))
        assertEquals(null, parsearDetalleDeError("""{"email": ["x"]}"""))
        assertEquals(null, parsearDetalleDeError("no es json"))
        assertEquals(null, parsearDetalleDeError(null))
    }

    @Test
    fun mensajeHttpUsaElDetalleDelBackend() {
        assertEquals(
            "Ya reseñaste este instituto.",
            mensajeHttp(400, """{"detail": "Ya reseñaste este instituto."}"""),
        )
        assertEquals("No se pudo completar la operación (error 403).", mensajeHttp(403, null))
        assertEquals("No se pudo completar la operación (error 404).", mensajeHttp(404, "<html></html>"))
        // 401, 429 y 5xx no muestran el texto del servidor.
        assertEquals("Tu sesión expiró. Volvé a iniciar sesión.", mensajeHttp(401, """{"detail": "x"}"""))
        assertEquals("Demasiados intentos. Esperá un minuto y volvé a probar.", mensajeHttp(429, """{"detail": "x"}"""))
        assertEquals("El servidor tuvo un problema. Probá de nuevo más tarde.", mensajeHttp(500, """{"detail": "x"}"""))
    }
}
