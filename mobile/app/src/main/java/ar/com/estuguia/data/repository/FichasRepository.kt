package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.CarreraFicha
import ar.com.estuguia.data.model.InstitutoFicha
import ar.com.estuguia.data.model.SolicitudCreada
import ar.com.estuguia.data.model.SolicitudInformacionRequest

/** Fichas de carrera e instituto, favoritos y solicitud de información. */
class FichasRepository(private val api: EstuGuiaApi) {

    suspend fun carrera(id: Int): CarreraFicha = api.carrera(id)

    suspend fun instituto(id: Int): InstitutoFicha = api.instituto(id)

    /** Guarda o quita la carrera de favoritos. Devuelve si quedó guardada. */
    suspend fun cambiarFavorito(id: Int, guardar: Boolean): Boolean =
        if (guardar) api.guardarFavorito(id).esFavorita else api.quitarFavorito(id).esFavorita

    /** Con consentimiento expreso (la casilla de la ficha). */
    suspend fun solicitarInformacion(id: Int, consulta: String): SolicitudCreada =
        api.solicitarInformacion(
            id,
            SolicitudInformacionRequest(consentimiento = true, consulta = consulta.trim()),
        )
}
