package ar.com.estuguia.ui.screens.admin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.ResumenPanel
import ar.com.estuguia.data.repository.AdminRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.screens.fichas.Aviso
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AdminUiState(
    val resumen: ResumenPanel? = null,
    val cargando: Boolean = true,
    val actualizando: Boolean = false,
    val error: Boolean = false,
)

class AdminViewModel(private val admin: AdminRepository) : ViewModel() {

    private val _estado = MutableStateFlow(AdminUiState())
    val estado: StateFlow<AdminUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    private var vistaUnaVez = false

    init {
        cargar()
    }

    /** Carga inicial o "Reintentar". */
    fun cargar() {
        _estado.update { it.copy(cargando = it.resumen == null, error = false) }
        pedir()
    }

    /** Al volver a la pantalla (la primera vez ya cargó `init`). */
    fun alVolver() {
        if (vistaUnaVez) pedir() else vistaUnaVez = true
    }

    /** Deslizar para actualizar. */
    fun actualizar() {
        _estado.update { it.copy(actualizando = true) }
        pedir()
    }

    private fun pedir() {
        viewModelScope.launch {
            try {
                val resumen = admin.resumen()
                _estado.value = AdminUiState(resumen = resumen, cargando = false)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                val hayDatos = _estado.value.resumen != null
                _estado.update { it.copy(cargando = false, actualizando = false, error = !hayDatos) }
                if (hayDatos) _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                AdminViewModel(app.contenedor.adminRepository)
            }
        }
    }
}
