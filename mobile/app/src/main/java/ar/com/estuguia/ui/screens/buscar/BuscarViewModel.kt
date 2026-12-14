package ar.com.estuguia.ui.screens.buscar

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.toRoute
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.model.Busqueda
import ar.com.estuguia.data.model.CarreraBreve
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.InstitutoResumen
import ar.com.estuguia.data.model.OpcionesBuscador
import ar.com.estuguia.data.model.Ubicacion
import ar.com.estuguia.data.model.Zona
import ar.com.estuguia.data.repository.CatalogoRepository
import ar.com.estuguia.ui.navigation.RutaBuscar
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException

/** Carreras de un instituto en la página, como `grupo` en `buscar.html`. */
data class GrupoInstituto(
    val instituto: InstitutoResumen,
    /** Localidad y partido de la primera sede de la primera carrera. */
    val ubicacion: Ubicacion?,
    val carreras: List<CarreraLista>,
)

data class BuscarUiState(
    val opciones: OpcionesBuscador? = null,
    /** Lo aplicado: lo que muestran los resultados. */
    val busqueda: Busqueda = Busqueda(),
    /** Lo que se está marcando en el panel de filtros (antes de aplicar). */
    val borrador: Busqueda = Busqueda(),
    /** Texto del buscador (se aplica con "Buscar"). */
    val texto: String = "",
    val cargando: Boolean = true,
    val error: Boolean = false,
    val total: Int = 0,
    val pagina: Int = 1,
    val paginas: Int = 1,
    val grupos: List<GrupoInstituto> = emptyList(),
    val tendencia: List<CarreraBreve> = emptyList(),
    val zonaTendencia: Zona? = null,
    val filtrosInvalidos: Boolean = false,
    val panelAbierto: Boolean = false,
)

/** Agrupa una página de resultados por instituto, en el orden en que llegan. */
fun agruparPorInstituto(carreras: List<CarreraLista>): List<GrupoInstituto> =
    carreras.groupBy { it.instituto.id }.values.map { lista ->
        GrupoInstituto(lista.first().instituto, lista.first().ubicacion, lista)
    }

/** Cantidad de páginas de 12 resultados (al menos 1). */
fun cantidadPaginas(total: Int, porPagina: Int = CatalogoRepository.POR_PAGINA): Int =
    maxOf(1, (total + porPagina - 1) / porPagina)

/** La búsqueda que trae la ruta (las preferencias del test son casillas). */
fun busquedaInicial(ruta: RutaBuscar): Busqueda {
    val seleccion = buildMap {
        ruta.turno?.takeIf { it.isNotBlank() }?.let { put(Busqueda.TURNO, setOf(it)) }
        ruta.modalidad?.takeIf { it.isNotBlank() }?.let { put(Busqueda.MODALIDAD, setOf(it)) }
    }
    return Busqueda(texto = ruta.texto.orEmpty(), seleccion = seleccion, area = ruta.area)
}

class BuscarViewModel(
    private val catalogo: CatalogoRepository,
    ruta: RutaBuscar,
) : ViewModel() {

    private val inicial = busquedaInicial(ruta)

    private val _estado = MutableStateFlow(
        BuscarUiState(busqueda = inicial, borrador = inicial, texto = inicial.texto),
    )
    val estado: StateFlow<BuscarUiState> = _estado.asStateFlow()

    private var trabajo: Job? = null

    init {
        viewModelScope.launch {
            try {
                val opciones = catalogo.opciones()
                _estado.update { it.copy(opciones = opciones) }
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                // Sin opciones no se muestran los filtros; la búsqueda sigue.
            }
        }
        buscar(inicial, 1)
    }

    fun cambiarTexto(texto: String) = _estado.update { it.copy(texto = texto) }

    /** Botón "Buscar": aplica el texto con los filtros que ya había. */
    fun aplicarTexto() {
        val busqueda = _estado.value.busqueda.copy(texto = _estado.value.texto)
        buscar(busqueda, 1)
    }

    fun abrirPanel() = _estado.update { it.copy(panelAbierto = true, borrador = it.busqueda) }

    fun cerrarPanel() = _estado.update { it.copy(panelAbierto = false) }

    fun alternar(grupo: String, valor: String) =
        _estado.update { it.copy(borrador = it.borrador.alternar(grupo, valor)) }

    fun elegirArea(area: Int?) = _estado.update { it.copy(borrador = it.borrador.copy(area = area)) }

    fun aplicarFiltros() {
        val estado = _estado.value
        _estado.update { it.copy(panelAbierto = false) }
        buscar(estado.borrador.copy(texto = estado.texto), 1)
    }

    /** "Limpiar" y "Quitar filtros": `buscar/` sin parámetros, como la web. */
    fun limpiar() {
        _estado.update { it.copy(panelAbierto = false, texto = "") }
        buscar(Busqueda(), 1)
    }

    /** Cambiar el orden vuelve a buscar, como `buscar.js`. */
    fun ordenar(orden: String) {
        val estado = _estado.value
        buscar(estado.busqueda.copy(orden = orden, texto = estado.texto), 1)
    }

    fun irAPagina(pagina: Int) = buscar(_estado.value.busqueda, pagina)

    fun reintentar() = buscar(_estado.value.busqueda, _estado.value.pagina)

    private fun buscar(busqueda: Busqueda, pagina: Int) {
        trabajo?.cancel()
        _estado.update {
            it.copy(busqueda = busqueda, borrador = busqueda, cargando = true, error = false, pagina = pagina)
        }
        trabajo = viewModelScope.launch {
            try {
                val tendencias = async { runCatching { catalogo.tendencias(busqueda) }.getOrNull() }
                var invalidos = false
                val resultados = try {
                    catalogo.buscar(busqueda, pagina)
                } catch (error: HttpException) {
                    if (error.code() != 400) throw error
                    // Como la web: los filtros no válidos se ignoran.
                    invalidos = true
                    catalogo.buscar(Busqueda(texto = busqueda.texto, orden = Busqueda.ORDEN_POR_DEFECTO), pagina)
                }
                val tendencia = tendencias.await()
                _estado.update {
                    it.copy(
                        cargando = false,
                        total = resultados.count,
                        paginas = cantidadPaginas(resultados.count),
                        grupos = agruparPorInstituto(resultados.results),
                        tendencia = tendencia?.carreras.orEmpty(),
                        zonaTendencia = tendencia?.zona,
                        filtrosInvalidos = invalidos,
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                _estado.update { it.copy(cargando = false, error = true) }
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaBuscar>()
                BuscarViewModel(app.contenedor.catalogoRepository, ruta)
            }
        }
    }
}
