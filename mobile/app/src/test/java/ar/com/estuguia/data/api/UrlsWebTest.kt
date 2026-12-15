package ar.com.estuguia.data.api

import org.junit.Assert.assertEquals
import org.junit.Test

class UrlsWebTest {

    @Test
    fun terminosEnElEmulador() = assertEquals(
        "http://10.0.2.2:8000/terminos/",
        UrlsWeb.terminos("http://10.0.2.2:8000/api/v1/"),
    )

    @Test
    fun terminosConAdbReverse() = assertEquals(
        "http://127.0.0.1:8000/terminos/",
        UrlsWeb.terminos("http://127.0.0.1:8000/api/v1/"),
    )

    @Test
    fun terminosEnProduccion() = assertEquals(
        "https://estuguia.example.org/terminos/",
        UrlsWeb.terminos("https://estuguia.example.org/api/v1/"),
    )

    @Test
    fun baseSinApiSeUsaTalCual() = assertEquals(
        "https://estuguia.example.org/",
        UrlsWeb.raizWeb("https://estuguia.example.org"),
    )

    @Test
    fun fichasParaCompartir() {
        val base = "http://127.0.0.1:8000/api/v1/"
        assertEquals("http://127.0.0.1:8000/carreras/12/", UrlsWeb.fichaCarrera(12, base))
        assertEquals("http://127.0.0.1:8000/institutos/3/", UrlsWeb.fichaInstituto(3, base))
        assertEquals("http://127.0.0.1:8000/privacidad/", UrlsWeb.privacidad(base))
    }
}
