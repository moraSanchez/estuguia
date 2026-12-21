package ar.com.estuguia.data.repository

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.AporteEnviado
import ar.com.estuguia.data.model.DenunciaComunidad
import ar.com.estuguia.data.model.EdicionPublicacion
import ar.com.estuguia.data.model.EdicionRespuesta
import ar.com.estuguia.data.model.NotificacionComunidad
import ar.com.estuguia.data.model.NotificacionLeida
import ar.com.estuguia.data.model.NuevaDenuncia
import ar.com.estuguia.data.model.NuevaPublicacion
import ar.com.estuguia.data.model.NuevaRespuesta
import ar.com.estuguia.data.model.OpcionesComunidad
import ar.com.estuguia.data.model.Paginado
import ar.com.estuguia.data.model.Publicacion
import ar.com.estuguia.data.model.VotoComunidad
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.withContext
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException
import retrofit2.Response
import java.util.Collections

/** Filtros de la pestaña Comunidad (`?q=&categoria=&orden=`). */
data class FiltrosComunidad(
    val texto: String = "",
    val categoria: String = "",
    val orden: String = ORDEN_POR_DEFECTO,
    /** Solo esa publicación: la que se abrió desde una notificación. */
    val publicacion: Int? = null,
) {
    companion object {
        const val ORDEN_POR_DEFECTO = "recientes"
        const val CATEGORIA_RESENAS = "resenas"
    }
}

/** Un archivo elegido para adjuntar a una publicación, todavía sin subir. */
class AdjuntoNuevo(val nombre: String, val tipo: String, val bytes: ByteArray)

/** Comunidad (decisión 04): lectura para todos, participación con cuenta. */
class ComunidadRepository(private val api: EstuGuiaApi) {

    suspend fun publicaciones(filtros: FiltrosComunidad, pagina: Int): Paginado<Publicacion> =
        api.publicaciones(
            texto = filtros.texto.trim().ifBlank { null },
            categoria = filtros.categoria.ifBlank { null },
            orden = filtros.orden.takeIf { it != FiltrosComunidad.ORDEN_POR_DEFECTO },
            pagina = pagina,
            publicacion = filtros.publicacion,
        )

    /** Respuestas a publicaciones propias, la más nueva primero. */
    suspend fun notificaciones(): Paginado<NotificacionComunidad> = api.notificacionesComunidad()

    /** Al abrirla; también marca las otras de esa publicación. */
    suspend fun marcarLeida(id: Int): NotificacionLeida = api.marcarNotificacionLeida(id)

    suspend fun marcarTodasLeidas(): Int = api.marcarNotificacionesLeidas().sinLeer

    /**
     * Publicación que tiene que abrir la pestaña Comunidad: la de la
     * notificación que se tocó en «Mis consultas».
     */
    private val _publicacionPorAbrir = MutableStateFlow<Int?>(null)
    val publicacionPorAbrir: StateFlow<Int?> = _publicacionPorAbrir.asStateFlow()

    fun abrirPublicacion(id: Int) {
        _publicacionPorAbrir.value = id
    }

    fun publicacionAbierta() {
        _publicacionPorAbrir.value = null
    }

    suspend fun opciones(): OpcionesComunidad = api.opcionesComunidad()

    /** JSON, o multipart si lleva [adjunto] (como el formulario del sitio). */
    suspend fun publicar(publicacion: NuevaPublicacion, adjunto: AdjuntoNuevo? = null): AporteEnviado {
        if (adjunto == null) return api.publicar(publicacion)
        val campos = buildMap {
            put("tipo", texto(publicacion.tipo))
            put("categoria", texto(publicacion.categoria))
            publicacion.institutoId?.let { put("instituto_id", texto(it.toString())) }
            publicacion.carreraId?.let { put("carrera_id", texto(it.toString())) }
            publicacion.puntaje?.let { put("puntaje", texto(it.toString())) }
            put("titulo", texto(publicacion.titulo))
            put("texto", texto(publicacion.texto))
            put("relacion", texto(publicacion.relacion))
            put("normas", texto(publicacion.normas.toString()))
        }
        return api.publicarConAdjunto(campos, parteAdjunto(adjunto))
    }

    /** Cambios del autor; con [adjunto], en multipart para reemplazar el archivo. */
    suspend fun editarPublicacion(id: Int, cambios: EdicionPublicacion, adjunto: AdjuntoNuevo?): AporteEnviado {
        if (adjunto == null) return api.editarPublicacion(id, cambios)
        val campos = mapOf(
            "titulo" to texto(cambios.titulo),
            "texto" to texto(cambios.texto),
            "categoria" to texto(cambios.categoria),
        )
        return api.editarPublicacionConAdjunto(id, campos, parteAdjunto(adjunto))
    }

    suspend fun eliminarPublicacion(id: Int) = sinCuerpo(api.eliminarPublicacion(id))

    suspend fun alternarGuardada(id: Int): Boolean = api.alternarGuardada(id).guardada

    suspend fun votar(id: Int): VotoComunidad = api.votar(id)

    suspend fun responder(id: Int, texto: String, relacion: String): AporteEnviado =
        api.responder(id, NuevaRespuesta(texto.trim(), relacion))

    suspend fun denunciar(id: Int, motivo: String, detalle: String = ""): DenunciaComunidad =
        api.denunciar(id, NuevaDenuncia(motivo, detalle.trim()))

    suspend fun editarRespuesta(id: Int, texto: String): AporteEnviado =
        api.editarRespuesta(id, EdicionRespuesta(texto.trim()))

    suspend fun eliminarRespuesta(id: Int) = sinCuerpo(api.eliminarRespuesta(id))

    suspend fun denunciarRespuesta(id: Int, motivo: String, detalle: String = ""): DenunciaComunidad =
        api.denunciarRespuesta(id, NuevaDenuncia(motivo, detalle.trim()))

    /** Imágenes adjuntas ya bajadas, por URL. */
    private val imagenes = LruCache<String, Bitmap>(MAXIMO_IMAGENES)

    /**
     * La imagen adjunta, achicada para la pantalla, o null si no se pudo
     * bajar. Por el mismo cliente (token y `User-Agent` de la app).
     */
    suspend fun imagenAdjunta(url: String): Bitmap? {
        imagenes.get(url)?.let { return it }
        val ruta = rutaAdjunto(url) ?: return null
        val bitmap = try {
            api.adjuntoComunidad(ruta).use { cuerpo ->
                val bytes = cuerpo.bytes()
                withContext(Dispatchers.Default) { decodificarAchicada(bytes, LADO_MAXIMO_IMAGEN) }
            }
        } catch (error: CancellationException) {
            throw error
        } catch (_: Exception) {
            null
        }
        bitmap?.let { imagenes.put(url, it) }
        return bitmap
    }

    /** Los bytes del adjunto (para abrir el PDF). Lanza si no se pudo bajar. */
    suspend fun archivoAdjunto(url: String): ByteArray {
        val ruta = rutaAdjunto(url) ?: throw IllegalArgumentException("No es un adjunto de la comunidad.")
        return api.adjuntoComunidad(ruta).use { it.bytes() }
    }

    private fun texto(valor: String): RequestBody = valor.toRequestBody(TIPO_TEXTO)

    private fun parteAdjunto(adjunto: AdjuntoNuevo): MultipartBody.Part = MultipartBody.Part.createFormData(
        "adjunto",
        nombreConExtension(adjunto.nombre, adjunto.tipo),
        adjunto.bytes.toRequestBody(adjunto.tipo.toMediaTypeOrNull()),
    )

    /** Los DELETE responden 204: un error se lanza como el resto. */
    private fun sinCuerpo(respuesta: Response<Unit>) {
        if (!respuesta.isSuccessful) throw HttpException(respuesta)
    }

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
        const val MAXIMO_IMAGENES = 20
        const val LADO_MAXIMO_IMAGEN = 1080
        val TIPO_TEXTO = "text/plain; charset=utf-8".toMediaType()
    }
}

/** Decodifica achicando de a potencias de 2 hasta que el lado mayor entre en [lado]. */
private fun decodificarAchicada(bytes: ByteArray, lado: Int): Bitmap? {
    val medidas = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, medidas)
    if (medidas.outWidth <= 0 || medidas.outHeight <= 0) return null
    var muestra = 1
    while (maxOf(medidas.outWidth, medidas.outHeight) / (muestra * 2) >= lado) muestra *= 2
    return BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply { inSampleSize = muestra })
}

// --- Adjuntos (`apps.comunidad.adjuntos`) ------------------------------

/** `TAMANIO_MAXIMO`: 10 MB. */
const val TAMANIO_MAXIMO_ADJUNTO = 10 * 1024 * 1024
const val ADJUNTO_NO_ADMITIDO = "Formato no admitido. Subí una imagen JPG, PNG o WebP, o un PDF."
const val ADJUNTO_MUY_PESADO = "El archivo no puede pesar más de 10 MB."

/** Tipos que acepta el selector de archivos (`accept` del sitio). */
val TIPOS_ADJUNTO = arrayOf("image/jpeg", "image/png", "image/webp", "application/pdf")

private val EXTENSION_POR_TIPO = mapOf(
    "image/jpeg" to "jpg",
    "image/png" to "png",
    "image/webp" to "webp",
    "application/pdf" to "pdf",
)
private val EXTENSIONES_ADJUNTO = setOf("jpg", "jpeg", "png", "webp", "pdf")

/**
 * El servidor decide por la extensión del nombre: si el selector dio un
 * nombre sin ella (pasa con algunas galerías), se agrega la del tipo.
 */
fun nombreConExtension(nombre: String, tipo: String): String {
    val base = nombre.ifBlank { "archivo" }
    val extension = base.substringAfterLast('.', "").lowercase()
    if (extension in EXTENSIONES_ADJUNTO) return base
    return EXTENSION_POR_TIPO[tipo.lowercase()]?.let { "$base.$it" } ?: base
}

/** El error que daría el servidor, o null si el archivo se puede subir. */
fun errorAdjunto(nombre: String, tipo: String, tamanio: Int): String? = when {
    nombreConExtension(nombre, tipo).substringAfterLast('.', "").lowercase() !in EXTENSIONES_ADJUNTO ->
        ADJUNTO_NO_ADMITIDO
    tamanio > TAMANIO_MAXIMO_ADJUNTO -> ADJUNTO_MUY_PESADO
    else -> null
}

/**
 * Ruta (con la `?v=`) de una URL de `autor_foto`, para pedirla siempre al
 * servidor de la API: el token de la sesión nunca viaja a otro host y no
 * importa si el servidor armó la URL con `http` detrás del proxy. Null si
 * no es una foto de autor.
 */
fun rutaFotoAutor(url: String): String? = rutaEnLaApi(url, RUTA_FOTO_AUTOR)

/** Lo mismo para `adjunto.url` (`/api/v1/comunidad/adjuntos/12/`). */
fun rutaAdjunto(url: String): String? = rutaEnLaApi(url, RUTA_ADJUNTO)

private fun rutaEnLaApi(url: String, permitida: Regex): String? {
    val ruta = if (url.startsWith("/")) {
        url
    } else {
        val http = url.toHttpUrlOrNull() ?: return null
        http.encodedPath + (http.encodedQuery?.let { "?$it" } ?: "")
    }
    return ruta.takeIf { permitida.matches(it) }
}

private val RUTA_FOTO_AUTOR = Regex("/api/v1/comunidad/autores/\\d+/foto/(\\?[^/]*)?")
private val RUTA_ADJUNTO = Regex("/api/v1/comunidad/adjuntos/\\d+/")
