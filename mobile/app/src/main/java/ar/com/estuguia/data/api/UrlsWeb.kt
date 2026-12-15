package ar.com.estuguia.data.api

import ar.com.estuguia.BuildConfig

/**
 * Páginas de la web de EstuGuía que la app abre en el navegador. Se arman
 * desde la URL de la API configurada en el build, así sirven igual en
 * desarrollo local (`http://10.0.2.2:8000`) y en producción.
 */
object UrlsWeb {

    /** `http://host:puerto/api/v1/` → `http://host:puerto/`. */
    fun raizWeb(apiBaseUrl: String): String {
        val indice = apiBaseUrl.indexOf("/api/")
        val raiz = if (indice >= 0) apiBaseUrl.substring(0, indice) else apiBaseUrl
        return raiz.trimEnd('/') + "/"
    }

    fun terminos(apiBaseUrl: String = BuildConfig.API_BASE_URL): String =
        raizWeb(apiBaseUrl) + "terminos/"

    fun privacidad(apiBaseUrl: String = BuildConfig.API_BASE_URL): String =
        raizWeb(apiBaseUrl) + "privacidad/"

    /** Ficha de carrera en la web, para "Compartir". */
    fun fichaCarrera(id: Int, apiBaseUrl: String = BuildConfig.API_BASE_URL): String =
        raizWeb(apiBaseUrl) + "carreras/$id/"

    /** Ficha de instituto en la web, para "Compartir". */
    fun fichaInstituto(id: Int, apiBaseUrl: String = BuildConfig.API_BASE_URL): String =
        raizWeb(apiBaseUrl) + "institutos/$id/"

    /** Editor del panel del equipo; la web pide iniciar sesión. */
    fun editorCarrera(id: Int, apiBaseUrl: String = BuildConfig.API_BASE_URL): String =
        raizWeb(apiBaseUrl) + "panel/carreras/$id/"
}
