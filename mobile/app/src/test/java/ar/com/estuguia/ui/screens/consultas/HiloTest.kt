package ar.com.estuguia.ui.screens.consultas

import ar.com.estuguia.data.model.CarreraDeCuenta
import ar.com.estuguia.data.model.ConsultaDetalle
import ar.com.estuguia.data.model.EstadoLead
import ar.com.estuguia.data.model.Referencia
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class HiloTest {

    private fun consulta(
        estado: String,
        abierto: Boolean = false,
        revocadoEn: String? = null,
        cerradoEn: String? = null,
        vistoEn: String? = null,
        publicada: Boolean = true,
    ) = ConsultaDetalle(
        id = 1,
        carrera = CarreraDeCuenta(2, "Enfermería", Referencia(3, "ISFD 1"), null, publicada = publicada),
        estado = estado,
        estadoNombre = estado,
        consentimientoEn = "2026-12-01T10:00:00-03:00",
        revocadoEn = revocadoEn,
        vistoEn = vistoEn,
        cerradoEn = cerradoEn,
        hiloAbierto = abierto,
        mensajes = emptyList(),
    )

    @Test
    fun cajaSoloConElHiloAbierto() {
        assertEquals(PieHilo.Caja, pieHilo(consulta(EstadoLead.EN_CONVERSACION, abierto = true)))
    }

    @Test
    fun revocadoConFecha() {
        val pie = pieHilo(consulta(EstadoLead.REVOCADO, revocadoEn = "2026-12-05T12:00:00-03:00"))
        assertTrue(pie is PieHilo.Revocado)
        assertTrue((pie as PieHilo.Revocado).texto.startsWith("Revocaste el permiso el 5/12/2026. "))
    }

    @Test
    fun cerradoSinFecha() {
        val pie = pieHilo(consulta(EstadoLead.CERRADO)) as PieHilo.Cerrado
        assertTrue(pie.texto.startsWith("Cerraste esta consulta. Si necesitás algo más"))
    }

    @Test
    fun cerradaPermiteVolverAConsultar() {
        val pie = pieHilo(consulta(EstadoLead.CERRADO)) as PieHilo.Cerrado
        assertEquals(2, pie.carreraId)
    }

    @Test
    fun cerradaSinCarreraPublicadaNoOfreceConsultar() {
        val pie = pieHilo(consulta(EstadoLead.CERRADO, publicada = false)) as PieHilo.Cerrado
        assertNull(pie.carreraId)
        assertFalse(pie.texto.contains("consulta nueva"))
    }

    @Test
    fun pendienteOErrorSinEntregar() {
        assertTrue(pieHilo(consulta(EstadoLead.PENDIENTE)) is PieHilo.SinEntregar)
        assertTrue(pieHilo(consulta(EstadoLead.ERROR_ENVIO)) is PieHilo.SinEntregar)
    }

    @Test
    fun notaSegunElInstituto() {
        assertTrue(notaDelInstituto(consulta(EstadoLead.ENVIADO))!!.startsWith("El instituto todavía no abrió"))
        assertEquals(
            "El instituto vio tu consulta el 1/12/2026 18:20.",
            notaDelInstituto(consulta(EstadoLead.VISTO, vistoEn = "2026-12-01T21:20:00Z")),
        )
        assertNull(notaDelInstituto(consulta(EstadoLead.EN_CONVERSACION)))
    }

    @Test
    fun validacionDeLaCaja() {
        assertFalse(puedeEnviar(""))
        assertFalse(puedeEnviar("   \n "))
        assertTrue(puedeEnviar("Hola"))
        assertTrue(puedeEnviar("x".repeat(LARGO_MAXIMO_MENSAJE)))
        assertFalse(puedeEnviar("x".repeat(LARGO_MAXIMO_MENSAJE + 1)))
    }

    @Test
    fun avisosDeCerrar() {
        assertEquals("Cerraste la consulta.", avisoCerrada(true).texto)
        assertEquals("Esa consulta ya estaba cerrada.", avisoCerrada(false).texto)
    }
}
