package ar.com.estuguia.data.api

import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.LoginRequest
import ar.com.estuguia.data.model.LogoutRequest
import ar.com.estuguia.data.model.Paginado
import ar.com.estuguia.data.model.RegistroRequest
import ar.com.estuguia.data.model.TokenRefreshRequest
import ar.com.estuguia.data.model.TokenRefreshResponse
import ar.com.estuguia.data.model.Tokens
import retrofit2.Call
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query

/**
 * Endpoints de `/api/v1/` que usa la app. Contrato: `docs/api/openapi.yaml`.
 * Las rutas son relativas a `BuildConfig.API_BASE_URL`.
 */
interface EstuGuiaApi {

    @POST("auth/login/")
    suspend fun login(@Body cuerpo: LoginRequest): Tokens

    /**
     * Crea la cuenta (RF01) y responde 201 con los tokens. La cuenta queda
     * activa enseguida. Si los datos no son válidos responde 400 con un
     * mensaje por campo (ver [parsearErroresDeCampo]).
     */
    @POST("auth/registro/")
    suspend fun registro(@Body cuerpo: RegistroRequest): Tokens

    /** Responde 205 sin cuerpo; invalida el refresh token. */
    @POST("auth/logout/")
    suspend fun logout(@Body cuerpo: LogoutRequest): Response<Unit>

    /** Búsqueda y filtros de carreras (RF04). Los parámetros null se omiten. */
    @GET("catalogo/carreras/")
    suspend fun carreras(
        @Query("q") q: String? = null,
        @Query("page") pagina: Int = 1,
        @Query("page_size") tamanioPagina: Int? = null,
    ): Paginado<CarreraLista>
}

/**
 * Refresco del token, aparte porque lo usa el [TokenAuthenticator] de forma
 * síncrona y con un cliente sin autenticador (para no entrar en bucle).
 */
interface AuthRefreshApi {

    @POST("auth/token/refrescar/")
    fun refrescar(@Body cuerpo: TokenRefreshRequest): Call<TokenRefreshResponse>
}
