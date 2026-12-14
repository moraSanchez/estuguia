package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.local.Sesion
import ar.com.estuguia.data.local.SesionStore
import ar.com.estuguia.data.model.LoginRequest
import ar.com.estuguia.data.model.LogoutRequest
import ar.com.estuguia.data.model.RegistroRequest
import ar.com.estuguia.data.model.Tokens
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged

/** Cómo está usando la app la persona. Decide la navegación. */
enum class Acceso {
    /** Primera vez o cerró sesión: se muestra el login. */
    SinElegir,

    /** Eligió explorar sin cuenta: ve el catálogo y la barra inferior. */
    Invitada,

    /** Tiene sesión iniciada. */
    Logueada,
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

    /** Inicia sesión y guarda los tokens. Lanza excepción si falla. */
    suspend fun login(email: String, password: String) {
        guardarSesion(api.login(LoginRequest(email.trim(), password)))
    }

    /**
     * Crea la cuenta y deja la sesión iniciada. Lanza `HttpException` 400
     * con los errores por campo si el backend rechaza los datos.
     */
    suspend fun registrar(
        nombre: String,
        email: String,
        password: String,
        declaraMayor18: Boolean,
        aceptaTerminos: Boolean,
    ) {
        val tokens = api.registro(
            RegistroRequest(
                email = email.trim(),
                nombre = nombre.trim(),
                password = password,
                declaraMayor18 = declaraMayor18,
                aceptaTerminos = aceptaTerminos,
            ),
        )
        guardarSesion(tokens)
    }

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

    private suspend fun guardarSesion(tokens: Tokens) {
        sesionStore.guardar(
            Sesion(
                access = tokens.access,
                refresh = tokens.refresh,
                nombre = tokens.usuario.nombre,
                email = tokens.usuario.email,
            ),
        )
    }
}
