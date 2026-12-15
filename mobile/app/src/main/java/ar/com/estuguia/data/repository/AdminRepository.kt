package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.AccionModeracionRequest
import ar.com.estuguia.data.model.MensajePanel
import ar.com.estuguia.data.model.Moderacion
import ar.com.estuguia.data.model.PublicarCarrerasRequest
import ar.com.estuguia.data.model.ResumenPanel
import ar.com.estuguia.data.model.RevisionCatalogo
import ar.com.estuguia.ui.screens.admin.FiltrosCatalogo
import retrofit2.HttpException

/**
 * Panel del equipo (`/api/v1/admin/`). El permiso lo valida el servidor en
 * cada pedido: si responde 403 porque a la cuenta le quitaron el acceso,
 * se refresca el perfil y la app deja de mostrar la pestaña Admin.
 */
class AdminRepository(
    private val api: EstuGuiaApi,
    private val perfil: PerfilRepository,
) {

    suspend fun resumen(): ResumenPanel = conPermiso { api.resumenAdmin() }

    suspend fun catalogo(filtros: FiltrosCatalogo): RevisionCatalogo = conPermiso {
        api.revisionCatalogo(
            estado = filtros.estado.ifEmpty { null },
            texto = filtros.texto.ifEmpty { null },
            incompletas = if (filtros.incompletas) "1" else null,
            orden = filtros.orden,
            pagina = filtros.pagina,
        )
    }

    /** Devuelve los mensajes para mostrar, también si alguna no se publicó. */
    suspend fun publicarCarreras(ids: List<Int>): List<MensajePanel> =
        conPermiso { api.publicarCarreras(PublicarCarrerasRequest(ids)).mensajes }

    suspend fun moderacion(filtro: String, pagina: Int): Moderacion =
        conPermiso { api.moderacion(filtro, pagina) }

    /** Devuelve el mensaje de confirmación. */
    suspend fun moderarPublicacion(id: Int, accion: String): String =
        conPermiso { api.moderarPublicacion(id, AccionModeracionRequest(accion)).mensaje }

    suspend fun moderarRespuesta(id: Int, accion: String): String =
        conPermiso { api.moderarRespuesta(id, AccionModeracionRequest(accion)).mensaje }

    private suspend fun <T> conPermiso(pedir: suspend () -> T): T = try {
        pedir()
    } catch (error: HttpException) {
        if (error.code() == 403) perfil.actualizar()
        throw error
    }
}
