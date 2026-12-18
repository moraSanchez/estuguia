package ar.com.estuguia.data.local

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import androidx.core.content.FileProvider
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** Un archivo elegido con el selector del sistema, ya leído. */
class ArchivoElegido(
    val nombre: String,
    val tipo: String,
    val bytes: ByteArray,
    /** El archivo pesa más que el máximo pedido (no se leyó entero). */
    val excedido: Boolean,
)

/**
 * Lee y escribe archivos con el `ContentResolver`: la foto que se elige
 * con el selector de fotos y la descarga de «mis datos» que se guarda con
 * "Guardar como" del sistema. Ninguno de los dos pide permisos.
 */
class Archivos(context: Context) {

    private val contexto = context.applicationContext
    private val resolver = contexto.contentResolver

    /** Lee hasta [maximo] bytes (+1 para saber si se pasa). */
    suspend fun leer(uri: Uri, maximo: Int): ArchivoElegido? = withContext(Dispatchers.IO) {
        runCatching {
            val nombre = resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
                ?.use { cursor -> if (cursor.moveToFirst()) cursor.getString(0) else null }
                ?: uri.lastPathSegment.orEmpty()
            val tipo = resolver.getType(uri) ?: "application/octet-stream"
            val bytes = resolver.openInputStream(uri)?.use { entrada ->
                val buffer = java.io.ByteArrayOutputStream()
                val parte = ByteArray(64 * 1024)
                var total = 0
                while (total <= maximo) {
                    val leidos = entrada.read(parte)
                    if (leidos < 0) break
                    buffer.write(parte, 0, leidos)
                    total += leidos
                }
                buffer.toByteArray()
            } ?: return@runCatching null
            ArchivoElegido(nombre, tipo, bytes, excedido = bytes.size > maximo)
        }.getOrNull()
    }

    /**
     * Guarda [bytes] en la caché de la app (`cache/<carpeta>/`) y devuelve
     * una `content://` que otra app puede leer (para abrir un PDF adjunto
     * con el visor del teléfono). Null si no se pudo escribir.
     */
    suspend fun compartible(carpeta: String, nombre: String, bytes: ByteArray): Uri? = withContext(Dispatchers.IO) {
        runCatching {
            val directorio = File(contexto.cacheDir, carpeta).apply { mkdirs() }
            // Solo el nombre, sin rutas: viene del servidor.
            val seguro = nombre.substringAfterLast('/').substringAfterLast('\\').ifBlank { "archivo" }
            val archivo = File(directorio, seguro)
            archivo.writeBytes(bytes)
            FileProvider.getUriForFile(contexto, "${contexto.packageName}.archivos", archivo)
        }.getOrNull()
    }

    /** Escribe [bytes] en el documento que eligió la persona. */
    suspend fun escribir(uri: Uri, bytes: ByteArray): Boolean = withContext(Dispatchers.IO) {
        runCatching {
            resolver.openOutputStream(uri, "wt")?.use { it.write(bytes) } != null
        }.getOrDefault(false)
    }
}
