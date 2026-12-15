package ar.com.estuguia.ui.screens.fichas

import ar.com.estuguia.data.model.LeadResumen
import ar.com.estuguia.data.model.SolicitudCreada
import ar.com.estuguia.ui.componentes.TipoMensaje
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AvisosFichaTest {

    private fun solicitud(estado: String, creado: Boolean) =
        SolicitudCreada(creado, LeadResumen(1, estado, "2026-12-01T10:00:00-03:00"))

    @Test
    fun solicitudEnviada() {
        val aviso = avisoSolicitud(solicitud("enviado", creado = true), "ISFD 1")
        assertEquals(TipoMensaje.Exito, aviso.tipo)
        assertTrue(aviso.texto.startsWith("Listo: le enviamos tus datos a ISFD 1 para que te contacte."))
    }

    @Test
    fun errorDeEnvioEsAviso() {
        val aviso = avisoSolicitud(solicitud("error_envio", creado = true), "ISFD 1")
        assertEquals(TipoMensaje.Aviso, aviso.tipo)
        assertTrue(aviso.texto.startsWith("Guardamos tu solicitud"))
    }

    @Test
    fun solicitudRepetida() = assertEquals(
        "Ya pediste información sobre esta carrera.",
        avisoSolicitud(solicitud("pendiente", creado = false), "ISFD 1").texto,
    )

    @Test
    fun favoritos() {
        assertEquals("Guardaste «Enfermería».", avisoFavorito(true, "Enfermería").texto)
        assertEquals("Quitaste «Enfermería» de tus favoritos.", avisoFavorito(false, "Enfermería").texto)
    }
}
