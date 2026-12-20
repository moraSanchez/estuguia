package ar.com.estuguia.data.api

import ar.com.estuguia.BuildConfig

/**
 * Páginas de la web de EstuGuía que la app comparte. Se arman
 * desde la URL de la API configurada en el build (por defecto,
 * `https://estuguia.onrender.com`).
 */
object UrlsWeb {

    /** `http://host:puerto/api/v1/` → `http://host:puerto/`. */
    fun raizWeb(apiBaseUrl: String): String {
        val indice = apiBaseUrl.indexOf("/api/")
        val raiz = if (indice >= 0) apiBaseUrl.substring(0, indice) else apiBaseUrl
        return raiz.trimEnd('/') + "/"
    }

    /** Ficha de carrera en la web, para "Compartir". */
    fun fichaCarrera(id: Int, apiBaseUrl: String = BuildConfig.API_BASE_URL): String =
        raizWeb(apiBaseUrl) + "carreras/$id/"

    /** Ficha de instituto en la web, para "Compartir". */
    fun fichaInstituto(id: Int, apiBaseUrl: String = BuildConfig.API_BASE_URL): String =
        raizWeb(apiBaseUrl) + "institutos/$id/"

    /** Bandeja del panel institucional, que está solo en la web (decisión 07). */
    fun consultasDelInstituto(apiBaseUrl: String = BuildConfig.API_BASE_URL): String =
        raizWeb(apiBaseUrl) + "panel/instituto/consultas/"
}
