package ar.com.estuguia.data.api

import retrofit2.HttpException
import java.io.IOException

/** Traduce un error de red o HTTP a un mensaje para mostrar al usuario. */
fun Throwable.mensajeParaUsuario(): String = when (this) {
    is HttpException -> when (code()) {
        401 -> "Tu sesión expiró. Volvé a iniciar sesión."
        429 -> "Demasiados intentos. Esperá un minuto y volvé a probar."
        in 500..599 -> "El servidor tuvo un problema. Probá de nuevo más tarde."
        else -> "No se pudo completar la operación (error ${code()})."
    }
    is IOException ->
        "No se pudo conectar con el servidor. Revisá tu conexión."
    else -> "Ocurrió un error inesperado."
}
