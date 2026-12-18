package ar.com.estuguia.data.repository

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.ContrasenaRequest
import ar.com.estuguia.data.model.EliminarCuentaRequest
import ar.com.estuguia.data.model.OpcionesPerfil
import ar.com.estuguia.data.model.PerfilResumen
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException

/** Lo que se guarda con "Guardar cambios" (sin la foto). */
data class CambiosPerfil(
    val nombre: String,
    val nombreVisible: String,
    val localidadId: Int?,
    val rangoEtario: String,
    val areasInteres: List<Int>,
)

/**
 * La cuenta logueada (RF03): los datos de la barra superior (nombre para
 * mostrar, iniciales, foto y consultas sin leer) y «Mi perfil». Se
 * refrescan al entrar y al volver a la app; si falla la red se mantiene lo
 * último que se tenía.
 */
class PerfilRepository(private val api: EstuGuiaApi) {

    private val _resumen = MutableStateFlow<PerfilResumen?>(null)
    val resumen: StateFlow<PerfilResumen?> = _resumen.asStateFlow()

    /** Foto de perfil (WebP 256 × 256), o null si no tiene. */
    private val _foto = MutableStateFlow<Bitmap?>(null)
    val foto: StateFlow<Bitmap?> = _foto.asStateFlow()
    private var versionFoto = 0

    suspend fun actualizar() {
        try {
            recibir(api.perfil())
        } catch (error: CancellationException) {
            throw error
        } catch (_: Exception) {
            // Sin conexión o sesión vencida: la barra usa los datos guardados.
        }
    }

    /** Como [actualizar], pero avisa si falla (para la pantalla del perfil). */
    suspend fun cargar(): PerfilResumen = api.perfil().also { recibir(it) }

    suspend fun opciones(): OpcionesPerfil = api.opcionesPerfil()

    suspend fun editar(cambios: CambiosPerfil): PerfilResumen {
        val cuerpo = buildJsonObject {
            put("nombre", JsonPrimitive(cambios.nombre))
            put("nombre_visible", JsonPrimitive(cambios.nombreVisible))
            put("localidad_id", cambios.localidadId?.let { JsonPrimitive(it) } ?: JsonNull)
            put("rango_etario", JsonPrimitive(cambios.rangoEtario))
            put("areas_interes_ids", JsonArray(cambios.areasInteres.map { JsonPrimitive(it) }))
        }
        return api.editarPerfil(cuerpo).also { recibir(it) }
    }

    suspend fun subirFoto(nombre: String, tipo: String, bytes: ByteArray): PerfilResumen {
        val parte = MultipartBody.Part.createFormData(
            "foto",
            nombre.ifBlank { "foto" },
            bytes.toRequestBody(tipo.toMediaTypeOrNull()),
        )
        return api.subirFoto(parte).also { recibir(it) }
    }

    suspend fun quitarFoto(): PerfilResumen = api.quitarFoto().also { recibir(it) }

    suspend fun misDatos(formato: String): ByteArray = api.misDatos(formato).use { it.bytes() }

    /**
     * Contraseña de «Privacidad y seguridad». Devuelve el aviso del servidor y deja el perfil
     * al día (`tiene_contrasena` pasa a true al crear la primera). Lanza
     * [HttpException]: 400 con los errores por campo o 429.
     */
    suspend fun cambiarContrasena(actual: String, nueva: String, repetida: String): String {
        val respuesta = api.cambiarContrasena(ContrasenaRequest(actual, nueva, repetida))
        recibir(respuesta.perfil)
        return respuesta.mensaje
    }

    /** Lanza [HttpException] (400 con el mensaje) si no se pudo. */
    suspend fun eliminarCuenta(confirmacion: String, contrasena: String) {
        val respuesta = api.eliminarCuenta(EliminarCuentaRequest(confirmacion, contrasena))
        if (!respuesta.isSuccessful) throw HttpException(respuesta)
        olvidar()
    }

    fun olvidar() {
        _resumen.value = null
        _foto.value = null
        versionFoto = 0
    }

    private suspend fun recibir(perfil: PerfilResumen) {
        _resumen.value = perfil
        if (!perfil.tieneAvatar) {
            _foto.value = null
            versionFoto = 0
        } else if (perfil.avatarVersion != versionFoto || _foto.value == null) {
            // La versión cambia con cada foto: solo se baja si es nueva.
            val bitmap = try {
                api.fotoPerfil().use { cuerpo ->
                    val bytes = cuerpo.bytes()
                    BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                }
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                null // Sin foto por ahora: se muestran las iniciales.
            }
            if (bitmap != null) {
                _foto.value = bitmap
                versionFoto = perfil.avatarVersion
            }
        }
    }
}
