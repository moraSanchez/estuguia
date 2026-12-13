package ar.com.estuguia.ui.screens.inicio

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.Inicio
import ar.com.estuguia.data.repository.CatalogoRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class InicioUiState(
    val cargando: Boolean = true,
    val error: Boolean = false,
    val inicio: Inicio? = null,
    /** Texto del buscador del hero. */
    val texto: String = "",
    /** Sugerencias de `inicio.js`; `null` oculta el desplegable. */
    val sugerencias: List<CarreraLista>? = null,
    /** La consulta que dio las [sugerencias] (para "Ver todos los resultados"). */
    val consultaSugerida: String = "",
)

class InicioViewModel(private val catalogo: CatalogoRepository) : ViewModel() {

    private val _estado = MutableStateFlow(InicioUiState())
    val estado: StateFlow<InicioUiState> = _estado.asStateFlow()

    private var sugerir: Job? = null

    init {
        cargar()
    }

    fun cargar() {
        _estado.update { it.copy(cargando = true, error = false) }
        viewModelScope.launch {
            try {
                val inicio = catalogo.inicio()
                _estado.update { it.copy(cargando = false, inicio = inicio) }
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                _estado.update { it.copy(cargando = false, error = true) }
            }
        }
    }

    /** Como `inicio.js`: desde 2 letras y 250 ms después de dejar de escribir. */
    fun cambiarTexto(texto: String) {
        _estado.update { it.copy(texto = texto) }
        sugerir?.cancel()
        val consulta = texto.trim()
        if (consulta.length < MINIMO_LETRAS) {
            cerrarSugerencias()
            return
        }
        sugerir = viewModelScope.launch {
            delay(ESPERA_MS)
            try {
                val resultados = catalogo.sugerencias(consulta)
                _estado.update { it.copy(sugerencias = resultados, consultaSugerida = consulta) }
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                cerrarSugerencias()
            }
        }
    }

    fun cerrarSugerencias() {
        _estado.update { it.copy(sugerencias = null) }
    }

    companion object {
        const val MINIMO_LETRAS = 2
        const val ESPERA_MS = 250L

        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                InicioViewModel(app.contenedor.catalogoRepository)
            }
        }
    }
}
