package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.Busqueda
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.Inicio
import ar.com.estuguia.data.model.OpcionesBuscador
import ar.com.estuguia.data.model.Paginado
import ar.com.estuguia.data.model.Tendencias
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Inicio, buscador y popularidad (RF04, RF13). */
class CatalogoRepository(private val api: EstuGuiaApi) {

    private val candado = Mutex()
    private var opciones: OpcionesBuscador? = null

    private val _contactoEmail = MutableStateFlow("")

    /** Correo del pie de página; llega con el inicio. */
    val contactoEmail: StateFlow<String> = _contactoEmail.asStateFlow()

    suspend fun inicio(): Inicio = api.inicio().also { _contactoEmail.value = it.contactoEmail }

    /** Opciones del buscador; se piden una vez por sesión de la app. */
    suspend fun opciones(): OpcionesBuscador = candado.withLock {
        opciones ?: api.filtros().also { opciones = it }
    }

    /** Una página de resultados (12 por página, como la web). */
    suspend fun buscar(busqueda: Busqueda, pagina: Int): Paginado<CarreraLista> =
        api.carreras(
            q = busqueda.texto.trim().takeIf { it.isNotEmpty() },
            provincias = busqueda.valores(Busqueda.ZONA),
            modalidades = busqueda.valores(Busqueda.MODALIDAD),
            duraciones = busqueda.valores(Busqueda.DURACION),
            turnos = busqueda.valores(Busqueda.TURNO),
            gestiones = busqueda.valores(Busqueda.GESTION),
            area = busqueda.area,
            orden = busqueda.orden.takeIf { it != Busqueda.ORDEN_POR_DEFECTO },
            pagina = pagina,
        )

    /** "En tendencia en {zona}" del buscador. */
    suspend fun tendencias(busqueda: Busqueda): Tendencias =
        api.tendencias(busqueda.valores(Busqueda.ZONA))

    /**
     * Sugerencias del buscador del inicio (las 5 primeras), como
     * `inicio.js`. Al mandar `page_size` no cuentan como búsqueda.
     */
    suspend fun sugerencias(consulta: String): List<CarreraLista> =
        api.carreras(q = consulta.trim(), tamanioPagina = SUGERENCIAS).results

    companion object {
        const val POR_PAGINA = 12
        const val SUGERENCIAS = 5
    }
}
