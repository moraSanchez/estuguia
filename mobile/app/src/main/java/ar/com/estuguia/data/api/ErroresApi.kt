package ar.com.estuguia.data.api

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import retrofit2.HttpException
import java.io.IOException

/**
 * Traduce un error de red o HTTP a un mensaje para mostrar al usuario.
 * Ante otro 4xx usa el `detail` del backend, que es el mismo texto que
 * muestra la web. Si el cuerpo ya se leyó, cae en el mensaje genérico.
 */
fun Throwable.mensajeParaUsuario(): String = when (this) {
    is HttpException -> mensajeHttp(code(), runCatching { response()?.errorBody()?.string() }.getOrNull())
    is IOException ->
        "No se pudo conectar con el servidor. Revisá tu conexión."
    else -> "Ocurrió un error inesperado."
}

/** El mensaje para un código HTTP, con el `detail` del cuerpo si lo hay. */
fun mensajeHttp(codigo: Int, cuerpo: String?): String = when (codigo) {
    401 -> "Tu sesión expiró. Volvé a iniciar sesión."
    429 -> "Demasiados intentos. Esperá un minuto y volvé a probar."
    in 500..599 -> "El servidor tuvo un problema. Probá de nuevo más tarde."
    else -> parsearDetalleDeError(cuerpo)
        ?: "No se pudo completar la operación (error $codigo)."
}

/**
 * Errores de validación de un 400 de DRF, por campo. El cuerpo de error
 * se puede leer una sola vez: llamar a esta función una vez por error.
 */
fun HttpException.erroresDeCampo(): Map<String, String> = parsearErroresDeCampo(cuerpoDeError())

/** El cuerpo del error, o null. También se puede leer una sola vez. */
fun HttpException.cuerpoDeError(): String? = runCatching { response()?.errorBody()?.string() }.getOrNull()

private val jsonErrores = Json { ignoreUnknownKeys = true }

/**
 * Convierte el cuerpo de un 400 de DRF en `campo → mensaje`. Acepta las dos
 * formas que devuelve el backend:
 * - `{"email": ["Ya existe…"], "password": ["Muy corta.", "Muy común."]}`
 * - `{"detail": "…", "code": "…"}` (el `code` no es un mensaje y se omite).
 *
 * Si hay varios mensajes para un campo, se unen con un espacio. Un cuerpo
 * vacío o que no es JSON devuelve un mapa vacío.
 */
fun parsearErroresDeCampo(cuerpo: String?): Map<String, String> {
    if (cuerpo.isNullOrBlank()) return emptyMap()
    val elemento = runCatching { jsonErrores.parseToJsonElement(cuerpo) }.getOrNull()
    val raiz = elemento as? JsonObject ?: return emptyMap()
    return raiz
        .filterKeys { it != "code" }
        .mapNotNull { (campo, valor) -> textoDeError(valor)?.let { campo to it } }
        .toMap()
}

private fun textoDeError(valor: JsonElement): String? = when (valor) {
    is JsonPrimitive -> valor.contentOrNull?.takeIf { it.isNotBlank() }
    is JsonArray -> valor
        .mapNotNull { (it as? JsonPrimitive)?.contentOrNull }
        .filter { it.isNotBlank() }
        .joinToString(" ")
        .ifBlank { null }
    else -> null
}

/** El `code` de un error `{detail, code}` del backend, o null. */
fun parsearCodigoDeError(cuerpo: String?): String? {
    if (cuerpo.isNullOrBlank()) return null
    val raiz = runCatching { jsonErrores.parseToJsonElement(cuerpo) }.getOrNull() as? JsonObject
    return (raiz?.get("code") as? JsonPrimitive)?.contentOrNull
}

/** El `detail` de un error `{detail, code}` del backend, o null. */
fun parsearDetalleDeError(cuerpo: String?): String? = parsearTextoDeError(cuerpo, "detail")

/** El texto de una clave de un error del backend (ej.: `email`), o null. */
fun parsearTextoDeError(cuerpo: String?, clave: String): String? {
    if (cuerpo.isNullOrBlank()) return null
    val raiz = runCatching { jsonErrores.parseToJsonElement(cuerpo) }.getOrNull() as? JsonObject
    return raiz?.get(clave)?.let(::textoDeError)
}

/** Errores de una lista del 400 (schema `{non_field_errors, filas}`), en el orden en que se mandó. */
data class ErroresFilas(val general: String?, val filas: List<Map<String, String>>)

/** Los errores de la lista [clave], o null si no tiene. */
fun parsearErroresDeFilas(cuerpo: String?, clave: String): ErroresFilas? {
    if (cuerpo.isNullOrBlank()) return null
    val raiz = runCatching { jsonErrores.parseToJsonElement(cuerpo) }.getOrNull() as? JsonObject
    val lista = raiz?.get(clave) as? JsonObject ?: return null
    return ErroresFilas(
        general = lista["non_field_errors"]?.let(::textoDeError),
        filas = (lista["filas"] as? JsonArray).orEmpty().map { parsearErroresDeCampo(it.toString()) },
    )
}
