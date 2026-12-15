package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.AporteEnviado
import ar.com.estuguia.data.model.DenunciaComunidad
import ar.com.estuguia.data.model.NuevaPublicacion
import ar.com.estuguia.data.model.NuevaRespuesta
import ar.com.estuguia.data.model.OpcionesComunidad
import ar.com.estuguia.data.model.Paginado
import ar.com.estuguia.data.model.Publicacion
import ar.com.estuguia.data.model.VotoComunidad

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

    suspend fun denunciar(id: Int): DenunciaComunidad = api.denunciar(id)
}
