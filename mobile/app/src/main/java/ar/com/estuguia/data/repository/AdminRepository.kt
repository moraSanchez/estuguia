package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.ResumenPanel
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

    private suspend fun <T> conPermiso(pedir: suspend () -> T): T = try {
        pedir()
    } catch (error: HttpException) {
        if (error.code() == 403) perfil.actualizar()
        throw error
    }
}
