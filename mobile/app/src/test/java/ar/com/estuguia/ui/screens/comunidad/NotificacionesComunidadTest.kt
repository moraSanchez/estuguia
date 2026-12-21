package ar.com.estuguia.ui.screens.comunidad

import ar.com.estuguia.data.model.NotificacionComunidad
import ar.com.estuguia.data.model.NotificacionLeida
import ar.com.estuguia.data.model.PerfilResumen
import ar.com.estuguia.ui.componentes.textoSinLeer
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class NotificacionesComunidadTest {

    private val json = Json { ignoreUnknownKeys = true }

    private fun notificacion(id: Int, publicacion: Int, leida: Boolean = false) = NotificacionComunidad(
        id = id,
        publicacionId = publicacion,
        publicacionTitulo = "¿Turno noche?",
        respuestaId = id * 10,
        actor = "Lucía M.",
        extracto = "Sí, hay turno noche.",
        leida = leida,
        creadaEn = "2026-12-20T20:45:00-03:00",
    )

    @Test
    fun `lee el schema Notificacion de la API`() {
        val leida = json.decodeFromString(
            NotificacionComunidad.serializer(),
            """{"id": 3, "publicacion_id": 7, "publicacion_titulo": "¿Turno noche?", "respuesta_id": 11,
               "actor": "Lucía M.", "extracto": "Sí.", "leida": false, "creada_en": "2026-12-20T20:45:00-03:00"}""",
        )
        assertEquals(notificacion(3, 7).copy(respuestaId = 11, extracto = "Sí."), leida)
        val marcada = json.decodeFromString(NotificacionLeida.serializer(), """{"publicacion_id": 7, "sin_leer": 2}""")
        assertEquals(NotificacionLeida(7, 2), marcada)
    }

    @Test
    fun `el perfil trae el contador y sin el campo queda en cero`() {
        val base = """"id": 1, "email": "a@example.com", "nombre": "Ana", "rol": "estudiante",
            "nombre_para_mostrar": "Ana", "iniciales": "A""""
        val con = json.decodeFromString(PerfilResumen.serializer(), "{$base, \"comunidad_sin_leer\": 4}")
        assertEquals(4, con.comunidadSinLeer)
        val sin = json.decodeFromString(PerfilResumen.serializer(), "{$base}")
        assertEquals(0, sin.comunidadSinLeer)
    }

    @Test
    fun `abrir una marca leidas las de esa publicacion`() {
        val lista = listOf(notificacion(1, 7), notificacion(2, 7), notificacion(3, 8))
        val despues = conLeidas(lista, publicacion = 7)!!
        assertTrue(despues[0].leida && despues[1].leida)
        assertFalse(despues[2].leida)
    }

    @Test
    fun `marcar todas`() {
        val lista = listOf(notificacion(1, 7), notificacion(3, 8, leida = true))
        assertTrue(conLeidas(lista)!!.all { it.leida })
        assertNull(conLeidas(null))
    }

    @Test
    fun `textos como en el sitio`() {
        assertEquals("Lucía M. respondió «¿Turno noche?»", tituloNotificacion(notificacion(1, 7)))
        assertEquals("1 respuesta sin leer", textoSinLeer(1))
        assertEquals("3 respuestas sin leer", textoSinLeer(3))
    }
}
