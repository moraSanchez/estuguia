package ar.com.estuguia.ui.screens.carreras

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.data.repository.CarrerasRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class CarrerasUiState(
    val consulta: String = "",
    val carreras: List<CarreraLista> = emptyList(),
    val total: Int = 0,
    val pagina: Int = 0,
    val hayMas: Boolean = false,
    val cargando: Boolean = true,
    val cargandoMas: Boolean = false,
    val error: String? = null,
    val errorMas: String? = null,
    val nombreUsuario: String = "",
)

@OptIn(FlowPreview::class)
class CarrerasViewModel(
    private val carrerasRepository: CarrerasRepository,
    private val authRepository: AuthRepository,
) : ViewModel() {

    private val _estado = MutableStateFlow(CarrerasUiState())
    val estado: StateFlow<CarrerasUiState> = _estado.asStateFlow()

    private var busqueda: Job? = null

    init {
        // Busca al dejar de escribir, sin pedir una página por cada tecla.
        viewModelScope.launch {
            _estado.map { it.consulta.trim() }
                .distinctUntilChanged()
                .debounce(DEMORA_BUSQUEDA_MS)
                .collect { buscar(it) }
        }
        viewModelScope.launch {
            authRepository.sesion.collect { sesion ->
                _estado.update { it.copy(nombreUsuario = sesion?.nombre.orEmpty()) }
            }
        }
    }

    fun cambiarConsulta(valor: String) = _estado.update { it.copy(consulta = valor) }

    fun reintentar() = buscar(_estado.value.consulta.trim())

    /** Pide la página siguiente al acercarse al final de la lista. */
    fun cargarMas() {
        val actual = _estado.value
        if (!actual.hayMas || actual.cargando || actual.cargandoMas) return
        val consulta = actual.consulta.trim()
        _estado.update { it.copy(cargandoMas = true, errorMas = null) }
        busqueda = viewModelScope.launch {
            runCatching { carrerasRepository.buscar(consulta, actual.pagina + 1) }
                .onSuccess { pagina ->
                    _estado.update {
                        it.copy(
                            carreras = it.carreras + pagina.results,
                            total = pagina.count,
                            pagina = actual.pagina + 1,
                            hayMas = pagina.next != null,
                            cargandoMas = false,
                        )
                    }
                }
                .onFailure { error ->
                    if (error is CancellationException) throw error
                    _estado.update {
                        it.copy(cargandoMas = false, errorMas = error.mensajeParaUsuario())
                    }
                }
        }
    }

    fun cerrarSesion() {
        viewModelScope.launch { authRepository.logout() }
    }

    private fun buscar(consulta: String) {
        busqueda?.cancel()
        _estado.update { it.copy(cargando = true, cargandoMas = false, error = null, errorMas = null) }
        busqueda = viewModelScope.launch {
            runCatching { carrerasRepository.buscar(consulta, 1) }
                .onSuccess { pagina ->
                    _estado.update {
                        it.copy(
                            carreras = pagina.results,
                            total = pagina.count,
                            pagina = 1,
                            hayMas = pagina.next != null,
                            cargando = false,
                        )
                    }
                }
                .onFailure { error ->
                    if (error is CancellationException) throw error
                    _estado.update {
                        it.copy(cargando = false, error = error.mensajeParaUsuario())
                    }
                }
        }
    }

    companion object {
        private const val DEMORA_BUSQUEDA_MS = 400L

        val Factory = viewModelFactory {
            initializer {
                val contenedor = (this[APPLICATION_KEY] as EstuGuiaApp).contenedor
                CarrerasViewModel(contenedor.carrerasRepository, contenedor.authRepository)
            }
        }
    }
}
