package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.ResumenPanel
import ar.com.estuguia.data.model.Tokens
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ResumenAdminTest {

    private val json = Json { ignoreUnknownKeys = true }

    private val resumen = json.decodeFromString<ResumenPanel>(
        """
        {"catalogo": {"borradores": 7, "publicadas": 12, "incompletas": 4, "listas_para_publicar": 3},
         "alertas": {"abiertas": 5, "altas": 2},
         "moderacion": {"pendientes": 1, "denunciadas": 6, "ocultas": 8, "respuestas": 9, "por_revisar": 16}}
        """,
    )

    @Test
    fun `las tarjetas del catalogo siguen el orden de la web`() {
        val tarjetas = tarjetasCatalogo(resumen.catalogo, resumen.alertas)
        assertEquals(
            listOf("Borradores por revisar" to 7, "Carreras publicadas" to 12, "Faltan datos" to 4, "Alertas de cambio" to 5),
            tarjetas.map { it.titulo to it.cantidad },
        )
        assertEquals("2 de prioridad alta", tarjetas.last().nota)
    }

    @Test
    fun `las tarjetas de moderacion siguen el orden de la web`() {
        assertEquals(
            listOf(
                "Publicaciones en moderación" to 1,
                "Con denuncias sin revisar" to 6,
                "Respuestas en moderación" to 9,
                "Ocultas" to 8,
            ),
            tarjetasModeracion(resumen.moderacion).map { it.titulo to it.cantidad },
        )
    }

    @Test
    fun `borradores listos en singular, plural y ninguno`() {
        assertNull(textoListasParaPublicar(0))
        assertEquals("1 borrador con datos completos, listo para publicar.", textoListasParaPublicar(1))
        assertEquals("3 borradores con datos completos, listos para publicar.", textoListasParaPublicar(3))
    }

    @Test
    fun `el login informa si es del equipo y sin el dato es que no`() {
        fun tokens(extra: String) = json.decodeFromString<Tokens>(
            """{"access": "a", "refresh": "r", "usuario": {"id": 1, "email": "a@b.c", "nombre": "Agus",
               "rol": "administradora", "declara_mayor_18": true$extra}}""",
        )
        assertTrue(tokens(""", "es_equipo": true""").usuario.esEquipo)
        assertFalse(tokens("").usuario.esEquipo)
    }
}
