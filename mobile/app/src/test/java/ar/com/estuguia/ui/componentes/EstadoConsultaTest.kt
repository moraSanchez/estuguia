package ar.com.estuguia.ui.componentes

import ar.com.estuguia.data.model.EstadoLead
import org.junit.Assert.assertEquals
import org.junit.Test

class EstadoConsultaTest {

    @Test
    fun tonoDeCadaEstado() {
        assertEquals(TonoEstado.Conversacion, tonoEstado(EstadoLead.EN_CONVERSACION))
        assertEquals(TonoEstado.Visto, tonoEstado(EstadoLead.VISTO))
        assertEquals(TonoEstado.Enviado, tonoEstado(EstadoLead.ENVIADO))
        assertEquals(TonoEstado.Pendiente, tonoEstado(EstadoLead.PENDIENTE))
        assertEquals(TonoEstado.Error, tonoEstado(EstadoLead.ERROR_ENVIO))
        assertEquals(TonoEstado.Apagado, tonoEstado(EstadoLead.REVOCADO))
        assertEquals(TonoEstado.Apagado, tonoEstado(EstadoLead.CERRADO))
    }
}
