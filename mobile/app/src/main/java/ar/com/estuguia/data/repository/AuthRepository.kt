package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.local.Sesion
import ar.com.estuguia.data.local.SesionStore
import ar.com.estuguia.data.model.LoginRequest
import ar.com.estuguia.data.model.LogoutRequest
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class AuthRepository(
    private val api: EstuGuiaApi,
    private val sesionStore: SesionStore,
) {

    val sesion: Flow<Sesion?> = sesionStore.sesion

    val estaLogueada: Flow<Boolean> = sesion.map { it != null }

    /** Inicia sesión y guarda los tokens. Lanza excepción si falla. */
    suspend fun login(email: String, password: String) {
        val tokens = api.login(LoginRequest(email.trim(), password))
        sesionStore.guardar(
            Sesion(
                access = tokens.access,
                refresh = tokens.refresh,
                nombre = tokens.usuario.nombre,
                email = tokens.usuario.email,
            ),
        )
    }

    /**
     * Invalida el refresh token en el servidor (si se puede) y borra la
     * sesión local siempre, aunque no haya conexión.
     */
    suspend fun logout() {
        val sesion = sesionStore.sesionActual()
        if (sesion != null) {
            try {
                api.logout(LogoutRequest(sesion.refresh))
            } catch (error: Exception) {
                // Sin conexión o token ya inválido: igual se cierra local.
                if (error is CancellationException) throw error
            }
        }
        sesionStore.borrar()
    }
}
