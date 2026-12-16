package ar.com.estuguia.data.api

import org.junit.Assert.assertEquals
import org.junit.Test

class UrlsWebTest {

    @Test
    fun raizEnElEmulador() = assertEquals(
        "http://10.0.2.2:8000/",
        UrlsWeb.raizWeb("http://10.0.2.2:8000/api/v1/"),
    )

    @Test
    fun raizConAdbReverse() = assertEquals(
        "http://127.0.0.1:8000/",
        UrlsWeb.raizWeb("http://127.0.0.1:8000/api/v1/"),
    )

    @Test
    fun raizEnProduccion() = assertEquals(
        "https://estuguia.example.org/",
        UrlsWeb.raizWeb("https://estuguia.example.org/api/v1/"),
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
    }
}
