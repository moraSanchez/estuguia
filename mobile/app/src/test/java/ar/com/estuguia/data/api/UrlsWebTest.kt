package ar.com.estuguia.data.api

import org.junit.Assert.assertEquals
import org.junit.Test

class UrlsWebTest {

    @Test
    fun raizEnProduccion() = assertEquals(
        "https://estuguia.onrender.com/",
        UrlsWeb.raizWeb("https://estuguia.onrender.com/api/v1/"),
    )

    @Test
    fun baseSinApiSeUsaTalCual() = assertEquals(
        "https://estuguia.example.org/",
        UrlsWeb.raizWeb("https://estuguia.example.org"),
    )

    @Test
    fun fichasParaCompartir() {
        val base = "https://estuguia.onrender.com/api/v1/"
        assertEquals("https://estuguia.onrender.com/carreras/12/", UrlsWeb.fichaCarrera(12, base))
        assertEquals("https://estuguia.onrender.com/institutos/3/", UrlsWeb.fichaInstituto(3, base))
    }

    @Test
    fun bandejaDelInstituto() = assertEquals(
        "https://estuguia.onrender.com/panel/instituto/consultas/",
        UrlsWeb.consultasDelInstituto("https://estuguia.onrender.com/api/v1/"),
    )
}
