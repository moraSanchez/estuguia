package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.Monitoreo
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MonitoreoReglasTest {

    private val json = Json { ignoreUnknownKeys = true }

    private val datos = json.decodeFromString<Monitoreo>(
        """
        {"resumen": {"abiertas": 3, "altas": 1},
         "fuentes": {"total": 9, "activas": 6, "con_error": 2, "pausadas": 1},
         "corrida": {"iniciada_en": "2027-03-05T12:05:00Z", "origen": "panel", "lanzada_por": "Agustina",
                     "fuentes_revisadas": 1, "cambios": 0, "errores": 1},
         "moderacion_por_revisar": 4, "filtro": "abiertas",
         "filtros": [{"valor": "abiertas", "etiqueta": "Por revisar"}],
         "pagina": 1, "paginas": 1,
         "alertas": [
           {"id": 7, "instituto_id": 2, "instituto": "Instituto de Prueba", "url": "https://instituto.example",
            "detectada_en": "2027-03-05T09:05:00-03:00", "prioridad": "alta", "prioridad_nombre": "Alta",
            "estado": "pendiente", "estado_nombre": "Pendiente", "abierta": true,
            "lineas": [{"tipo": "agregada", "texto": "Inscripción abierta"}],
            "motivo_descarte": "", "cerrada_por": null}]}
        """,
    )

    @Test
    fun `las tarjetas siguen el orden y los textos de la web`() {
        val tarjetas = tarjetasMonitoreo(datos)
        assertEquals(
            listOf("Alertas por revisar" to 3, "Fuentes vigiladas" to 6, "Fuentes con error" to 2),
            tarjetas.take(3).map { it.titulo to it.cantidad },
        )
        assertEquals(
            listOf("1 de prioridad alta", "de 9 cargadas", "caídas varias veces seguidas"),
            tarjetas.take(3).map { it.nota },
        )
    }

    @Test
    fun `la ultima corrida usa la hora argentina y los plurales de la web`() {
        val tarjeta = tarjetasMonitoreo(datos).last()
        assertEquals("Última corrida", tarjeta.titulo)
        assertEquals("05/03 09:05", tarjeta.valor)
        assertEquals("Desde el panel · Agustina", tarjeta.nota)
        assertEquals("1 revisada · 0 cambios · 1 error", tarjeta.detalle)
    }

    @Test
    fun `una corrida automatica no nombra a nadie`() {
        val corrida = datos.corrida!!.copy(
            origen = "comando", lanzadaPor = null, fuentesRevisadas = 8, cambios = 1, errores = 2,
        )
        val tarjeta = tarjetasMonitoreo(datos.copy(corrida = corrida)).last()
        assertEquals("Revisión automática", tarjeta.nota)
        assertEquals("8 revisadas · 1 cambio · 2 errores", tarjeta.detalle)
    }

    @Test
    fun `sin corridas`() {
        val tarjeta = tarjetasMonitoreo(datos.copy(corrida = null)).last()
        assertEquals("Nunca", tarjeta.valor)
        assertEquals("Todavía no se chequeó ninguna fuente", tarjeta.nota)
        assertNull(tarjeta.detalle)
    }

    @Test
    fun `la alerta se lee completa`() {
        val alerta = datos.alertas.single()
        assertTrue(alerta.abierta)
        assertEquals("Prioridad alta", textoPrioridad(alerta))
        assertEquals("agregada", alerta.lineas.single().tipo)
        assertNull(alerta.cerradaPor)
    }

    @Test
    fun `las acciones son las del servidor`() =
        assertEquals(listOf("revisar", "descartar"), AccionAlerta.entries.map { it.clave })
}
