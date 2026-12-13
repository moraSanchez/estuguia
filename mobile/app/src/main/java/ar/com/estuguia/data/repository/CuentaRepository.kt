package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.ConsultaCerrada
import ar.com.estuguia.data.model.ConsultaDetalle
import ar.com.estuguia.data.model.ConsultaLista
import ar.com.estuguia.data.model.Favorito
import ar.com.estuguia.data.model.MensajeNuevo
import ar.com.estuguia.data.model.Solicitud
import ar.com.estuguia.data.model.SolicitudRevocada
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import retrofit2.HttpException

/** Lo que muestra «Mis favoritos»: las guardadas y las solicitudes. */
data class MisFavoritos(
    val favoritos: List<Favorito>,
    val solicitudes: List<Solicitud>,
)

/**
 * «Mis favoritos» y «Mis consultas» (RF09, RF10). Después de leer un hilo
 * o escribir, refresca el perfil para que el contador de la barra
 * superior quede al día.
 */
class CuentaRepository(
    private val api: EstuGuiaApi,
    private val perfil: PerfilRepository,
) {

    suspend fun misFavoritos(): MisFavoritos = coroutineScope {
        val favoritos = async { api.misFavoritos() }
        val solicitudes = async { api.misSolicitudes() }
        MisFavoritos(favoritos.await(), solicitudes.await())
    }

    suspend fun quitarFavorito(carreraId: Int) {
        val respuesta = api.quitarDeMisFavoritos(carreraId)
        // 404: ya no estaba guardada (por ejemplo, desde otro dispositivo).
        if (!respuesta.isSuccessful && respuesta.code() != 404) throw HttpException(respuesta)
    }

    suspend fun revocar(id: Int): SolicitudRevocada = api.revocarSolicitud(id)

    suspend fun misConsultas(): List<ConsultaLista> = api.misConsultas()

    suspend fun consulta(id: Int): ConsultaDetalle = api.consulta(id).also { perfil.actualizar() }

    suspend fun enviarMensaje(id: Int, cuerpo: String): ConsultaDetalle =
        api.enviarMensaje(id, MensajeNuevo(cuerpo))

    suspend fun cerrar(id: Int): ConsultaCerrada = api.cerrarConsulta(id)
}
