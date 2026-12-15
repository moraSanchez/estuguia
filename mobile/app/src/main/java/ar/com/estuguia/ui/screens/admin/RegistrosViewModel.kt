package ar.com.estuguia.ui.screens.admin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.ConveniosPanel
import ar.com.estuguia.data.model.InstitutosPanel
import ar.com.estuguia.data.model.PaginaRegistros
import ar.com.estuguia.data.repository.AdminRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.screens.fichas.Aviso
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException

data class RegistrosUiState<P>(
    /** `null` hasta la primera respuesta. */
    val datos: P? = null,
    /** Los elegidos; pueden estar cargando todavía. */
    val filtros: FiltrosRegistros = FiltrosRegistros(),
    val textoBuscador: String = "",
    val cargando: Boolean = true,
    val actualizando: Boolean = false,
    val error: Boolean = false,
    /** 403: el mensaje del servidor. */
    val sinPermiso: String? = null,
)

/** Una lista del equipo con búsqueda, filtros, orden y páginas. */
abstract class RegistrosViewModel<P : PaginaRegistros>(
    private val traer: suspend (FiltrosRegistros) -> P,
) : ViewModel() {

    private val _estado = MutableStateFlow(RegistrosUiState<P>())
    val estado: StateFlow<RegistrosUiState<P>> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    /** Los de la lista que se está viendo, por si falla el próximo pedido. */
    private var aplicados = FiltrosRegistros()
    private var trabajo: Job? = null
    private var vistaUnaVez = false

    init {
        pedir()
    }

    /** "Reintentar". */
    fun cargar() {
        _estado.update { it.copy(cargando = true, error = false) }
        pedir()
    }

    /** Al volver, por ejemplo después de editar uno. */
    fun alVolver() {
        if (vistaUnaVez) pedir() else vistaUnaVez = true
    }

    fun actualizar() {
        _estado.update { it.copy(actualizando = true) }
        pedir()
    }

    fun cambiarBuscador(texto: String) = _estado.update { it.copy(textoBuscador = texto) }

    fun filtrar(clave: String, valor: String) =
        ir(_estado.value.filtros.run { copy(valores = valores + (clave to valor), pagina = 1) })

    fun ordenar(orden: String) = ir(_estado.value.filtros.copy(orden = orden, pagina = 1))

    fun buscar() = ir(_estado.value.run { filtros.copy(texto = textoBuscador.trim(), pagina = 1) })

    fun limpiarBuscador() {
        cambiarBuscador("")
        buscar()
    }

    fun irAPagina(pagina: Int) = ir(_estado.value.filtros.copy(pagina = pagina))

    private fun ir(filtros: FiltrosRegistros) {
        if (filtros == _estado.value.filtros) return
        _estado.update { it.copy(filtros = filtros, cargando = true) }
        pedir()
    }

    private fun pedir() {
        trabajo?.cancel()
        val pedido = _estado.value.filtros
        trabajo = viewModelScope.launch {
            try {
                val datos = traer(pedido)
                // Si la página ya no existe, el servidor devuelve la más cercana.
                val recibidos = pedido.copy(orden = datos.orden, pagina = datos.pagina)
                aplicados = recibidos
                _estado.update {
                    it.copy(
                        datos = datos,
                        filtros = recibidos,
                        cargando = false,
                        actualizando = false,
                        error = false,
                        sinPermiso = null,
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                if ((error as? HttpException)?.code() == 403) {
                    aplicados = FiltrosRegistros()
                    _estado.value = RegistrosUiState(cargando = false, sinPermiso = error.mensajeParaUsuario())
                    return@launch
                }
                val hayDatos = _estado.value.datos != null
                _estado.update {
                    it.copy(
                        filtros = if (hayDatos) aplicados else it.filtros,
                        cargando = false,
                        actualizando = false,
                        error = !hayDatos,
                    )
                }
                if (hayDatos) _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
        }
    }
}

class InstitutosViewModel(admin: AdminRepository) : RegistrosViewModel<InstitutosPanel>({ admin.institutos(it) }) {
    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                InstitutosViewModel(app.contenedor.adminRepository)
            }
        }
    }
}

class ConveniosViewModel(admin: AdminRepository) : RegistrosViewModel<ConveniosPanel>({ admin.convenios(it) }) {
    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                ConveniosViewModel(app.contenedor.adminRepository)
            }
        }
    }
}
