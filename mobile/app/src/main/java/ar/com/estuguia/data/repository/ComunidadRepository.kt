package ar.com.estuguia.data.repository

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.AporteEnviado
import ar.com.estuguia.data.model.DenunciaComunidad
import ar.com.estuguia.data.model.NuevaDenuncia
import ar.com.estuguia.data.model.NuevaPublicacion
import ar.com.estuguia.data.model.NuevaRespuesta
import ar.com.estuguia.data.model.OpcionesComunidad
import ar.com.estuguia.data.model.Paginado
import ar.com.estuguia.data.model.Publicacion
import ar.com.estuguia.data.model.VotoComunidad
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import java.util.Collections

/** Filtros de la pestaña Comunidad (`?q=&categoria=&orden=`). */
data class FiltrosComunidad(
    val texto: String = "",
    val categoria: String = "",
    val orden: String = ORDEN_POR_DEFECTO,
) {
    companion object {
        const val ORDEN_POR_DEFECTO = "recientes"
        const val CATEGORIA_RESENAS = "resenas"
    }
}

/** Comunidad (decisión 04): lectura para todos, participación con cuenta. */
class ComunidadRepository(private val api: EstuGuiaApi) {

    suspend fun publicaciones(filtros: FiltrosComunidad, pagina: Int): Paginado<Publicacion> =
        api.publicaciones(
            texto = filtros.texto.trim().ifBlank { null },
            categoria = filtros.categoria.ifBlank { null },
            orden = filtros.orden.takeIf { it != FiltrosComunidad.ORDEN_POR_DEFECTO },
            pagina = pagina,
        )

    suspend fun opciones(): OpcionesComunidad = api.opcionesComunidad()

    suspend fun publicar(publicacion: NuevaPublicacion): AporteEnviado = api.publicar(publicacion)

    suspend fun votar(id: Int): VotoComunidad = api.votar(id)

    suspend fun responder(id: Int, texto: String, relacion: String): AporteEnviado =
        api.responder(id, NuevaRespuesta(texto.trim(), relacion))

    suspend fun denunciar(id: Int, motivo: String): DenunciaComunidad =
        api.denunciar(id, NuevaDenuncia(motivo))

    /** Fotos ya bajadas, por URL (la `?v=` cambia con cada foto nueva). */
    private val fotos = LruCache<String, Bitmap>(MAXIMO_FOTOS)

    /** URLs que dieron error (404, sin red): no se reintentan en cada scroll. */
    private val sinFoto = Collections.synchronizedSet(mutableSetOf<String>())

    /**
     * La foto de `autor_foto`, o null si no se pudo bajar (se ven las
     * iniciales). Va por el mismo cliente que el resto de la API, así
     * conserva el `User-Agent` de la app.
     */
    suspend fun fotoAutor(url: String): Bitmap? {
        fotos.get(url)?.let { return it }
        if (url in sinFoto) return null
        val ruta = rutaFotoAutor(url) ?: return null
        val bitmap = try {
            api.fotoAutor(ruta).use { cuerpo ->
                val bytes = cuerpo.bytes()
                withContext(Dispatchers.Default) { BitmapFactory.decodeByteArray(bytes, 0, bytes.size) }
            }
        } catch (error: CancellationException) {
            throw error
        } catch (_: Exception) {
            null
        }
        if (bitmap == null) sinFoto += url else fotos.put(url, bitmap)
        return bitmap
    }

    private companion object {
        const val MAXIMO_FOTOS = 60
    }
}

/**
 * Ruta (con la `?v=`) de una URL de `autor_foto`, para pedirla siempre al
 * servidor de la API: el token de la sesión nunca viaja a otro host y no
 * importa si el servidor armó la URL con `http` detrás del proxy. Null si
 * no es una foto de autor.
 */
fun rutaFotoAutor(url: String): String? {
    val ruta = if (url.startsWith("/")) {
        url
    } else {
        val http = url.toHttpUrlOrNull() ?: return null
        http.encodedPath + (http.encodedQuery?.let { "?$it" } ?: "")
    }
    return ruta.takeIf { RUTA_FOTO_AUTOR.matches(it) }
}

private val RUTA_FOTO_AUTOR = Regex("/api/v1/comunidad/autores/\\d+/foto/(\\?[^/]*)?")
