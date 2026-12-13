package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.Paginado

class CarrerasRepository(private val api: EstuGuiaApi) {

    suspend fun buscar(consulta: String, pagina: Int): Paginado<CarreraLista> =
        api.carreras(
            q = consulta.trim().takeIf { it.isNotEmpty() },
            pagina = pagina,
            tamanioPagina = TAMANIO_PAGINA,
        )

    companion object {
        const val TAMANIO_PAGINA = 20
    }
}
