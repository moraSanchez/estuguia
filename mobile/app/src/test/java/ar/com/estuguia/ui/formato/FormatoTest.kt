package ar.com.estuguia.ui.formato

import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.LocalDate

class FormatoTest {

    @Test
    fun duracionEnteraSinDecimales() = assertEquals("3 años", formatearDuracion("3.0"))

    @Test
    fun duracionConDecimalUsaComa() = assertEquals("2,5 años", formatearDuracion("2.5"))

    @Test
    fun duracionDeUnAnioEnSingular() = assertEquals("1 año", formatearDuracion("1.0"))

    @Test
    fun modalidadADistancia() = assertEquals("A distancia", nombreModalidad("a_distancia"))

    @Test
    fun ubicacionSinSedesDiceAConfirmar() = assertEquals("A confirmar", textoUbicacion(emptyList()))

    @Test
    fun ubicacionSeparaConPunto() =
        assertEquals("Morón · Balvanera", textoUbicacion(listOf("Morón", "Balvanera")))

    @Test
    fun modalidadesConNombreLegible() = assertEquals(
        "Presencial, A distancia",
        textoModalidad(listOf("presencial", "a_distancia")),
    )

    @Test
    fun duracionNulaQuedaVacia() = assertEquals("", formatearDuracion(null))

    @Test
    fun inicialesComoElParcialDeLaWeb() {
        assertEquals("IDP", inicialesInstituto("Instituto de Prueba"))
        assertEquals("EDV", inicialesInstituto("Escuela Da Vinci"))
        assertEquals("I", inicialesInstituto("ISFD"))
    }

    @Test
    fun inicialesDeLasSugerenciasComoInicioJs() {
        // Como la web, saltea las palabras de 1 o 2 letras («Da»).
        assertEquals("EV", inicialesSugerencia("Escuela Da Vinci"))
        assertEquals("ISF", inicialesSugerencia("Instituto Superior de Formación Docente"))
        assertEquals("AB", inicialesSugerencia("ab"))
    }

    @Test
    fun fechaCortaDeFechaYDeFechaHora() {
        assertEquals("5/3/2027", fechaCorta("2027-03-05"))
        // 01:30 UTC del 6 es todavía el 5 en Buenos Aires.
        assertEquals("5/3/2027", fechaCorta("2027-03-06T01:30:00Z"))
        assertEquals("1/12/2026", fechaCorta("2026-12-01T10:00:00.123456-03:00"))
        assertEquals("", fechaCorta(null))
    }

    @Test
    fun rangoDeInscripcionComoLaFicha() = assertEquals(
        "del 3 de marzo al 15 de abril de 2027",
        rangoInscripcion("2027-03-03", "2027-04-15"),
    )

    @Test
    fun estadoDelPeriodo() {
        val hoy = LocalDate.of(2027, 3, 10)
        assertEquals(EstadoPeriodo.Abierta, estadoPeriodo("2027-03-10", "2027-03-20", hoy))
        assertEquals(EstadoPeriodo.Abierta, estadoPeriodo("2027-03-01", "2027-03-10", hoy))
        assertEquals(EstadoPeriodo.Proximamente, estadoPeriodo("2027-03-11", "2027-04-01", hoy))
        assertEquals(EstadoPeriodo.Cerrada, estadoPeriodo("2027-01-01", "2027-03-09", hoy))
    }

    @Test
    fun pluralComoDjango() {
        assertEquals("carrera", plural(1, "carrera"))
        assertEquals("carreras", plural(0, "carrera"))
        assertEquals("institutos", plural(3, "instituto"))
    }

    @Test
    fun fechaHoraEnBuenosAires() {
        assertEquals("5/3/2027 22:05", fechaHora("2027-03-06T01:05:00Z"))
        assertEquals("1/12/2026 09:30", fechaHora("2026-12-01T09:30:12.5-03:00"))
        assertEquals("", fechaHora(null))
        assertEquals("", fechaHora("2026-12-01"))
    }

    @Test
    fun fechaHoraConDosDigitos() {
        assertEquals("01/02/2027 09:05", fechaHoraDosDigitos("2027-02-01T09:05:00-03:00"))
        assertEquals("", fechaHoraDosDigitos(null))
    }

    @Test
    fun diaYMesCorto() {
        assertEquals("5/3", diaMesCorto("2027-03-06T01:05:00Z"))
        assertEquals("1/12", diaMesCorto("2026-12-01"))
    }

    @Test
    fun fechaConDosDigitos() {
        assertEquals("05/03/2027", fechaDosDigitos("2027-03-06T01:05:00Z"))
        assertEquals("01/12/2026", fechaDosDigitos("2026-12-01"))
        assertEquals("", fechaDosDigitos(null))
    }

    @Test
    fun tiempoDesdeComoDjango() {
        val ahora = java.time.Instant.parse("2026-12-10T12:00:00Z")
        assertEquals("0 minutos", tiempoDesde("2026-12-10T11:59:30Z", ahora))
        assertEquals("5 minutos", tiempoDesde("2026-12-10T11:55:00Z", ahora))
        assertEquals("1 hora, 30 minutos", tiempoDesde("2026-12-10T10:30:00Z", ahora))
        assertEquals("3 días, 2 horas", tiempoDesde("2026-12-07T10:00:00Z", ahora))
        // Solo unidades contiguas: 1 semana y 0 días, aunque haya horas.
        assertEquals("1 semana", tiempoDesde("2026-12-03T09:00:00Z", ahora))
        assertEquals("1 mes, 1 semana", tiempoDesde("2026-11-03T12:00:00Z", ahora))
        assertEquals("", tiempoDesde(null, ahora))
    }
}
