package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.api.parsearCodigoDeError
import ar.com.estuguia.data.api.parsearDetalleDeError
import ar.com.estuguia.data.local.Sesion
import ar.com.estuguia.data.local.SesionStore
import ar.com.estuguia.data.model.Detalle
import ar.com.estuguia.data.model.EmailRequest
import ar.com.estuguia.data.model.GoogleRequest
import ar.com.estuguia.data.model.LoginRequest
import ar.com.estuguia.data.model.LogoutRequest
import ar.com.estuguia.data.model.Reenvio
import ar.com.estuguia.data.model.RegistroPendiente
import ar.com.estuguia.data.model.RegistroRequest
import ar.com.estuguia.data.model.Tokens
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import java.io.IOException

/** Cómo está usando la app la persona. Decide la navegación. */
enum class Acceso {
    /** Primera vez o cerró sesión: se muestra el login. */
    SinElegir,

    /** Eligió explorar sin cuenta: ve el catálogo y la barra inferior. */
    Invitada,

    /** Tiene sesión iniciada. */
    Logueada,
}

/** Cuenta de Google nueva que espera las declaraciones («Un paso más»). */
data class GooglePendiente(val idToken: String, val email: String)

/** Resultado de `POST auth/google/`. */
sealed interface IngresoConGoogle {
    /** Sesión iniciada; la navegación cambia sola. */
    data object Listo : IngresoConGoogle

    /** Cuenta nueva: hay que pedir las declaraciones ([AuthRepository.googlePendiente]). */
    data object FaltanDeclaraciones : IngresoConGoogle

    data class Error(val mensaje: String) : IngresoConGoogle
}

class AuthRepository(
    private val api: EstuGuiaApi,
    private val sesionStore: SesionStore,
) {

    val sesion: Flow<Sesion?> = sesionStore.sesion

    val acceso: Flow<Acceso> = combine(sesion, sesionStore.modoInvitado) { sesion, invitada ->
        when {
            sesion != null -> Acceso.Logueada
            invitada -> Acceso.Invitada
            else -> Acceso.SinElegir
        }
    }.distinctUntilChanged()

    /**
     * Inicia sesión y guarda los tokens: en el teléfono con [recordar]
     * («Mantener sesión iniciada»), o solo en memoria. Lanza excepción si
     * falla (403 `cuenta_pendiente` si todavía no activó el correo).
     */
    suspend fun login(email: String, password: String, recordar: Boolean = true) {
        guardarSesion(api.login(LoginRequest(email.trim(), password)), recordar)
    }

    /** La cuenta de Google que espera «Un paso más», si hay. */
    @Volatile
    var googlePendiente: GooglePendiente? = null
        private set

    @Volatile
    private var cuentaRecienCreada = false

    /**
     * `true` una sola vez después de crear la cuenta con Google: como la web,
     * se muestra «¡Cuenta creada! Completá tu perfil.» y se va al perfil.
     */
    fun consumirCuentaRecienCreada(): Boolean = cuentaRecienCreada.also { cuentaRecienCreada = false }

    /**
     * Ingresa (o crea la cuenta) con el ID token de Google; la sesión queda
     * guardada en el teléfono. Si la cuenta es nueva y faltan las
     * declaraciones, la deja en [googlePendiente]. Lanza `IOException` si
     * no hay conexión.
     */
    suspend fun ingresarConGoogle(
        idToken: String,
        email: String,
        declaraMayor18: Boolean = false,
        aceptaTerminos: Boolean = false,
    ): IngresoConGoogle {
        val respuesta = api.google(GoogleRequest(idToken, declaraMayor18, aceptaTerminos))
        val tokens = respuesta.body()
        if (respuesta.isSuccessful && tokens != null) {
            googlePendiente = null
            cuentaRecienCreada = respuesta.code() == 201
            guardarSesion(tokens, recordar = true)
            return IngresoConGoogle.Listo
        }
        val cuerpo = try {
            respuesta.errorBody()?.string()
        } catch (error: IOException) {
            null
        }
        if (respuesta.code() == 400 && parsearCodigoDeError(cuerpo) == "faltan_declaraciones") {
            googlePendiente = GooglePendiente(idToken, email)
            return IngresoConGoogle.FaltanDeclaraciones
        }
        val mensaje = when (respuesta.code()) {
            429 -> "Demasiados intentos. Esperá un minuto y volvé a probar."
            in 500..599 -> "El servidor tuvo un problema. Probá de nuevo más tarde."
            else -> parsearDetalleDeError(cuerpo) ?: "No se pudo ingresar con Google. Probá de nuevo."
        }
        return IngresoConGoogle.Error(mensaje)
    }

    /** Si la cuenta que ingresó es del equipo, según el login o el último perfil. */
    suspend fun esEquipo(): Boolean = sesionStore.sesionActual()?.esEquipo == true

    suspend fun actualizarEsEquipo(esEquipo: Boolean) = sesionStore.actualizarEsEquipo(esEquipo)

    /** Volvió atrás desde «Un paso más» sin crear la cuenta. */
    fun olvidarGooglePendiente() {
        googlePendiente = null
    }

    suspend fun reenviarActivacion(email: String): Reenvio = api.reenviarActivacion(EmailRequest(email.trim()))

    suspend fun recuperarContrasena(email: String): Detalle = api.recuperarContrasena(EmailRequest(email.trim()))

    /**
     * Crea la cuenta, que queda pendiente hasta abrir el enlace del correo
     * (no inicia sesión). Lanza `HttpException` 400 con los errores por
     * campo si el backend rechaza los datos.
     */
    suspend fun registrar(
        nombre: String,
        email: String,
        password: String,
        declaraMayor18: Boolean,
        aceptaTerminos: Boolean,
    ): RegistroPendiente =
        api.registro(
            RegistroRequest(
                email = email.trim(),
                nombre = nombre.trim(),
                password = password,
                declaraMayor18 = declaraMayor18,
                aceptaTerminos = aceptaTerminos,
            ),
        )

    /** Recuerda que eligió explorar sin cuenta. */
    suspend fun entrarComoInvitada() {
        sesionStore.activarModoInvitado()
    }

    /**
     * Invalida el refresh token en el servidor (si se puede) y borra la
     * sesión local siempre, aunque no haya conexión. Como "Salir" en la
     * web, queda explorando sin cuenta (por defecto).
     */
    suspend fun logout(quedarComoInvitada: Boolean = true) {
        val sesion = sesionStore.sesionActual()
        if (sesion != null) {
            try {
                api.logout(LogoutRequest(sesion.refresh))
            } catch (error: Exception) {
                // Sin conexión o token ya inválido: igual se cierra local.
                if (error is CancellationException) throw error
            }
        }
        sesionStore.borrar(quedarComoInvitada)
    }

    /**
     * Después de eliminar la cuenta: los tokens ya no sirven, así que se
     * borra la sesión local sin llamar al servidor y queda como invitada.
     */
    suspend fun olvidarSesion() {
        sesionStore.borrar(quedarComoInvitada = true)
    }

    private suspend fun guardarSesion(tokens: Tokens, recordar: Boolean) {
        sesionStore.guardar(
            Sesion(
                access = tokens.access,
                refresh = tokens.refresh,
                nombre = tokens.usuario.nombre,
                email = tokens.usuario.email,
                esEquipo = tokens.usuario.esEquipo,
            ),
            recordar = recordar,
        )
    }
}
