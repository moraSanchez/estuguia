package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Cuerpo de `POST auth/login/` (schema `Login`). */
@Serializable
data class LoginRequest(
    val email: String,
    val password: String,
)

/**
 * Cuerpo de `POST auth/registro/` (schema `Registro`). El backend exige
 * que las dos declaraciones lleguen en `true`.
 */
@Serializable
data class RegistroRequest(
    val email: String,
    val nombre: String,
    val password: String,
    @SerialName("declara_mayor_18") val declaraMayor18: Boolean,
    @SerialName("acepta_terminos") val aceptaTerminos: Boolean,
)

/** Respuesta de login, registro y Google (schema `Tokens`). */
@Serializable
data class Tokens(
    val access: String,
    val refresh: String,
    val usuario: UsuarioResumen,
)

/** Datos del usuario que devuelve el login (schema `UsuarioResumen`). */
@Serializable
data class UsuarioResumen(
    val id: Int,
    val email: String,
    val nombre: String,
    val rol: String,
    @SerialName("declara_mayor_18") val declaraMayor18: Boolean,
    @SerialName("acepta_terminos_en") val aceptaTerminosEn: String? = null,
)

/** Cuerpo de `POST auth/token/refrescar/` (schema `TokenRefresh`). */
@Serializable
data class TokenRefreshRequest(
    val refresh: String,
)

/**
 * Respuesta de `POST auth/token/refrescar/`. El backend rota el refresh
 * token (`ROTATE_REFRESH_TOKENS`), así que también llega uno nuevo.
 */
@Serializable
data class TokenRefreshResponse(
    val access: String,
    val refresh: String? = null,
)

/** Cuerpo de `POST auth/logout/` (schema `Logout`). */
@Serializable
data class LogoutRequest(
    val refresh: String,
)
