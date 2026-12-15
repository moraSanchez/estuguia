package ar.com.estuguia.data.api

import android.os.Build
import ar.com.estuguia.BuildConfig
import ar.com.estuguia.data.local.SesionStore
import ar.com.estuguia.data.model.TokenRefreshRequest
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import okhttp3.Authenticator
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

/** Arma los clientes Retrofit/OkHttp contra `BuildConfig.API_BASE_URL`. */
object ClienteApi {

    private const val TIEMPO_LARGO_SEGUNDOS = 90

    private val RUTAS_LENTAS = listOf("/test/resultado/", "/regenerar/", "/chequear/", "/leads/reenviar/")

    val json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
    }

    fun crear(sesionStore: SesionStore): EstuGuiaApi {
        val base = clienteBase()
        val refreshApi = retrofit(base).create(AuthRefreshApi::class.java)
        val cliente = base.newBuilder()
            .addInterceptor(AuthInterceptor(sesionStore))
            .authenticator(TokenAuthenticator(sesionStore, refreshApi))
            .build()
        return retrofit(cliente).create(EstuGuiaApi::class.java)
    }

    /**
     * Identifica a la app ante el backend. El "okhttp/x" por defecto
     * figura en la lista de bots de las estadísticas (`PATRON_BOT`), así
     * que las búsquedas y vistas desde la app no se contarían.
     */
    val userAgent: String =
        "EstuGuiaAndroid/${BuildConfig.VERSION_NAME} (Linux; Android ${Build.VERSION.RELEASE})"

    private fun clienteBase(): OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .addInterceptor { chain ->
            chain.proceed(chain.request().newBuilder().header("User-Agent", userAgent).build())
        }
        // El resultado del test espera a la IA (hasta `IA_TIEMPO_TOTAL_SEGUNDOS`
        // en el backend) y «Chequear ahora», al sitio del instituto: esas
        // llamadas tienen más margen que el resto.
        .addInterceptor { chain ->
            val ruta = chain.request().url.encodedPath
            if (RUTAS_LENTAS.any { ruta.endsWith(it) }) {
                chain.withReadTimeout(TIEMPO_LARGO_SEGUNDOS, TimeUnit.SECONDS).proceed(chain.request())
            } else {
                chain.proceed(chain.request())
            }
        }
        .apply {
            if (BuildConfig.DEBUG) {
                addInterceptor(
                    HttpLoggingInterceptor().apply {
                        level = HttpLoggingInterceptor.Level.BASIC
                    },
                )
            }
        }
        .build()

    private fun retrofit(cliente: OkHttpClient): Retrofit = Retrofit.Builder()
        .baseUrl(BuildConfig.API_BASE_URL)
        .client(cliente)
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()
}

/**
 * Agrega `Authorization: Bearer <access>` si hay sesión. No lo agrega en
 * los endpoints de `auth/`, que no usan autenticación.
 */
private class AuthInterceptor(private val sesionStore: SesionStore) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        if (request.url.encodedPath.contains("/auth/")) {
            return chain.proceed(request)
        }
        // DataStore mantiene el valor en memoria tras la primera lectura.
        val access = runBlocking { sesionStore.sesionActual() }?.access
            ?: return chain.proceed(request)
        return chain.proceed(request.conBearer(access))
    }
}

/**
 * Ante un 401 intenta refrescar el access token una sola vez. Si el refresh
 * falla, borra la sesión y la app vuelve a la pantalla de login.
 */
private class TokenAuthenticator(
    private val sesionStore: SesionStore,
    private val refreshApi: AuthRefreshApi,
) : Authenticator {

    private val lock = Any()

    override fun authenticate(route: Route?, response: Response): Request? {
        val enviado = response.request.header("Authorization") ?: return null
        if (response.priorResponse != null) return null // ya se reintentó

        synchronized(lock) {
            val sesion = runBlocking { sesionStore.sesionActual() } ?: return null
            // Otro hilo ya lo refrescó mientras esperábamos.
            if (enviado != "Bearer ${sesion.access}") {
                return response.request.conBearer(sesion.access)
            }
            val nuevo = runCatching {
                refreshApi.refrescar(TokenRefreshRequest(sesion.refresh)).execute()
            }.getOrNull()
            val cuerpo = nuevo?.body()
            if (nuevo == null || !nuevo.isSuccessful || cuerpo == null) {
                // Solo se cierra la sesión si el servidor rechazó el token,
                // no por un corte de red ni por un error del servidor.
                if (nuevo != null && rechazaLaSesion(nuevo.code())) runBlocking { sesionStore.borrar() }
                return null
            }
            runBlocking {
                sesionStore.actualizarTokens(
                    access = cuerpo.access,
                    refresh = cuerpo.refresh ?: sesion.refresh,
                )
            }
            return response.request.conBearer(cuerpo.access)
        }
    }
}

/** Si la respuesta al refrescar dice que la sesión ya no sirve. */
internal fun rechazaLaSesion(codigoHttp: Int): Boolean = codigoHttp == 400 || codigoHttp == 401

private fun Request.conBearer(access: String): Request =
    newBuilder().header("Authorization", "Bearer $access").build()
