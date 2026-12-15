package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.AccionModeracionRequest
import ar.com.estuguia.data.model.BorradoPrevisto
import ar.com.estuguia.data.model.CarreraEditor
import ar.com.estuguia.data.model.CarreraGuardada
import ar.com.estuguia.data.model.CerrarAlertaRequest
import ar.com.estuguia.data.model.ConvenioEditor
import ar.com.estuguia.data.model.ConvenioGuardado
import ar.com.estuguia.data.model.ConveniosPanel
import ar.com.estuguia.data.model.FuentesMonitoreo
import ar.com.estuguia.data.model.InstitutoEditor
import ar.com.estuguia.data.model.InstitutoGuardado
import ar.com.estuguia.data.model.InstitutosPanel
import ar.com.estuguia.data.model.LeadDetalle
import ar.com.estuguia.data.model.LeadsPanel
import ar.com.estuguia.data.model.MensajePanel
import ar.com.estuguia.data.model.Moderacion
import ar.com.estuguia.data.model.Monitoreo
import ar.com.estuguia.data.model.OpcionesConvenio
import ar.com.estuguia.data.model.OpcionesEditor
import ar.com.estuguia.data.model.OpcionesInstituto
import ar.com.estuguia.data.model.PublicarCarrerasRequest
import ar.com.estuguia.data.model.ReenviarLeadsRequest
import ar.com.estuguia.data.model.ResumenPanel
import ar.com.estuguia.data.model.RevisionCatalogo
import ar.com.estuguia.ui.screens.admin.FiltrosCatalogo
import ar.com.estuguia.ui.screens.admin.FiltrosLeads
import ar.com.estuguia.ui.screens.admin.FiltrosRegistros
import kotlinx.serialization.json.JsonObject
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

    suspend fun opcionesEditor(): OpcionesEditor = conPermiso { api.opcionesEditor() }

    suspend fun carrera(id: Int): CarreraEditor = conPermiso { api.carreraParaEditar(id) }

    suspend fun guardarCarrera(id: Int, cambios: JsonObject): CarreraGuardada =
        conPermiso { api.guardarCarrera(id, cambios) }

    suspend fun darDeBajaCarrera(id: Int): CarreraGuardada = conPermiso { api.darDeBajaCarrera(id) }

    suspend fun moderacion(filtro: String, pagina: Int): Moderacion =
        conPermiso { api.moderacion(filtro, pagina) }

    /** Devuelve el mensaje de confirmación. */
    suspend fun moderarPublicacion(id: Int, accion: String): String =
        conPermiso { api.moderarPublicacion(id, AccionModeracionRequest(accion)).mensaje }

    suspend fun moderarRespuesta(id: Int, accion: String): String =
        conPermiso { api.moderarRespuesta(id, AccionModeracionRequest(accion)).mensaje }

    suspend fun monitoreo(filtro: String, pagina: Int): Monitoreo =
        conPermiso { api.monitoreo(filtro, pagina) }

    /** Devuelve el mensaje para mostrar; es un aviso si ya estaba cerrada. */
    suspend fun cerrarAlerta(id: Int, accion: String, motivo: String): MensajePanel =
        conPermiso { api.cerrarAlerta(id, CerrarAlertaRequest(accion, motivo)) }

    suspend fun fuentes(estado: String, pagina: Int): FuentesMonitoreo =
        conPermiso { api.fuentesMonitoreo(estado.ifEmpty { null }, pagina) }

    suspend fun importarSitios(): MensajePanel = conPermiso { api.importarSitios() }

    /** Es un aviso si no se pudo acceder al sitio. */
    suspend fun chequearFuente(id: Int): MensajePanel = conPermiso { api.chequearFuente(id) }

    /** Además de ser del equipo, pide el permiso para ver solicitudes. */
    suspend fun leads(filtros: FiltrosLeads): LeadsPanel = conPermiso {
        api.leads(
            estado = filtros.estado.ifEmpty { null },
            texto = filtros.texto.ifEmpty { null },
            orden = filtros.orden,
            pagina = filtros.pagina,
        )
    }

    suspend fun lead(id: Int): LeadDetalle = conPermiso { api.lead(id) }

    /** Manda un correo a cada instituto. Es un aviso si no salió ninguno. */
    suspend fun reenviarLeads(ids: List<Int>): MensajePanel =
        conPermiso { api.reenviarLeads(ReenviarLeadsRequest(ids)) }

    suspend fun institutos(filtros: FiltrosRegistros): InstitutosPanel =
        conPermiso { api.institutosEquipo(filtros.consulta()) }

    suspend fun opcionesInstituto(): OpcionesInstituto = conPermiso { api.opcionesInstituto() }

    suspend fun instituto(id: Int): InstitutoEditor = conPermiso { api.institutoParaEditar(id) }

    suspend fun agregarInstituto(datos: JsonObject): InstitutoGuardado = conPermiso { api.agregarInstituto(datos) }

    suspend fun guardarInstituto(id: Int, cambios: JsonObject): InstitutoGuardado =
        conPermiso { api.guardarInstituto(id, cambios) }

    suspend fun borradoInstituto(id: Int): BorradoPrevisto = conPermiso { api.borradoInstituto(id) }

    suspend fun borrarInstituto(id: Int): MensajePanel = conPermiso { api.borrarInstituto(id) }

    suspend fun convenios(filtros: FiltrosRegistros): ConveniosPanel =
        conPermiso { api.conveniosEquipo(filtros.consulta()) }

    suspend fun opcionesConvenio(): OpcionesConvenio = conPermiso { api.opcionesConvenio() }

    suspend fun convenio(id: Int): ConvenioEditor = conPermiso { api.convenioParaEditar(id) }

    suspend fun agregarConvenio(datos: JsonObject): ConvenioGuardado = conPermiso { api.agregarConvenio(datos) }

    suspend fun guardarConvenio(id: Int, cambios: JsonObject): ConvenioGuardado =
        conPermiso { api.guardarConvenio(id, cambios) }

    suspend fun borradoConvenio(id: Int): BorradoPrevisto = conPermiso { api.borradoConvenio(id) }

    suspend fun borrarConvenio(id: Int): MensajePanel = conPermiso { api.borrarConvenio(id) }

    private suspend fun <T> conPermiso(pedir: suspend () -> T): T = try {
        pedir()
    } catch (error: HttpException) {
        if (error.code() == 403) perfil.actualizar()
        throw error
    }
}
