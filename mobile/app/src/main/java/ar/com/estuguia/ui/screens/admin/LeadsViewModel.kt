package ar.com.estuguia.ui.screens.admin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.toRoute
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.LeadDetalle
import ar.com.estuguia.data.model.LeadsPanel
import ar.com.estuguia.data.repository.AdminRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.navigation.RutaLead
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

data class LeadsUiState(
    /** `null` hasta la primera respuesta. */
    val datos: LeadsPanel? = null,
    /** Los elegidos; pueden estar cargando todavía. */
    val filtros: FiltrosLeads = FiltrosLeads(),
    val textoBuscador: String = "",
    val seleccion: Set<Int> = emptySet(),
    val cargando: Boolean = true,
    val actualizando: Boolean = false,
    val error: Boolean = false,
    /** 403: el mensaje del servidor. */
    val sinPermiso: String? = null,
    val confirmarReenvio: Boolean = false,
    val reenviando: Boolean = false,
)

/** La lista de solicitudes de información. */
class LeadsViewModel(private val admin: AdminRepository) : ViewModel() {

    private val _estado = MutableStateFlow(LeadsUiState())
    val estado: StateFlow<LeadsUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    /** Los de la lista que se está viendo, por si falla el próximo pedido. */
    private var aplicados = FiltrosLeads()
    private var trabajo: Job? = null
    private var vistaUnaVez = false

    init {
        pedir()
    }

    /** "Reintentar". */
    fun cargar() {
        _estado.update { it.copy(cargando = true, error = false, sinPermiso = null) }
        pedir()
    }

    /** Al volver a la pantalla, por ejemplo desde el detalle. */
    fun alVolver() {
        if (vistaUnaVez) pedir() else vistaUnaVez = true
    }

    /** Deslizar para actualizar. */
    fun actualizar() {
        _estado.update { it.copy(actualizando = true) }
        pedir()
    }

    fun cambiarBuscador(texto: String) = _estado.update { it.copy(textoBuscador = texto) }

    fun elegirEstado(estado: String) = ir(_estado.value.filtros.copy(estado = estado, pagina = 1))

    fun elegirOrden(orden: String) = ir(_estado.value.filtros.copy(orden = orden, pagina = 1))

    fun buscar() = ir(_estado.value.run { filtros.copy(texto = textoBuscador.trim(), pagina = 1) })

    fun limpiarBuscador() {
        cambiarBuscador("")
        buscar()
    }

    fun irAPagina(pagina: Int) = ir(_estado.value.filtros.copy(pagina = pagina))

    private fun ir(filtros: FiltrosLeads) {
        if (filtros == _estado.value.filtros) return
        _estado.update { it.copy(filtros = filtros, cargando = true) }
        pedir()
    }

    private fun pedir() {
        trabajo?.cancel()
        val pedido = _estado.value.filtros
        trabajo = viewModelScope.launch {
            try {
                val datos = admin.leads(pedido)
                // Si la página ya no existe, el servidor devuelve la más cercana.
                val recibidos = pedido.copy(estado = datos.estado, orden = datos.orden, pagina = datos.pagina)
                val cambioDeLista = recibidos != aplicados
                aplicados = recibidos
                _estado.update {
                    it.copy(
                        datos = datos,
                        filtros = recibidos,
                        // Nunca queda marcada una solicitud que no está a la vista.
                        seleccion = if (cambioDeLista) emptySet() else it.seleccion intersect reenviables(datos.leads),
                        cargando = false,
                        actualizando = false,
                        error = false,
                        sinPermiso = null,
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                if (error.codigoHttp() == 403) {
                    aplicados = FiltrosLeads()
                    _estado.value = LeadsUiState(cargando = false, sinPermiso = error.mensajeParaUsuario())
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

    fun marcar(id: Int, marcada: Boolean) = _estado.update {
        if (it.reenviando) it else it.copy(seleccion = if (marcada) it.seleccion + id else it.seleccion - id)
    }

    /** Las de esta página que se pueden reenviar. */
    fun marcarTodas(marcadas: Boolean) = _estado.update {
        when {
            it.reenviando -> it
            marcadas -> it.copy(seleccion = reenviables(it.datos?.leads.orEmpty()))
            else -> it.copy(seleccion = emptySet())
        }
    }

    /** «Reenviar las seleccionadas»: manda correos, así que se confirma. */
    fun reenviar() = _estado.update {
        // Mientras llega otra lista, la selección es de la anterior.
        if (it.cargando || it.reenviando || it.seleccion.isEmpty()) it else it.copy(confirmarReenvio = true)
    }

    fun cancelarReenvio() = _estado.update { it.copy(confirmarReenvio = false) }

    fun confirmarReenvio() {
        val ids = _estado.value.seleccion.toList()
        if (_estado.value.reenviando || ids.isEmpty()) return cancelarReenvio()
        _estado.update { it.copy(confirmarReenvio = false, reenviando = true) }
        viewModelScope.launch {
            try {
                val mensaje = admin.reenviarLeads(ids)
                _estado.update { it.copy(seleccion = emptySet()) }
                _avisos.send(Aviso(mensaje.texto, tipoDe(mensaje)))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
            // Se recarga siempre: aun con un error de red pudieron enviarse.
            pedir()
            trabajo?.join()
            _estado.update { it.copy(reenviando = false) }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                LeadsViewModel(app.contenedor.adminRepository)
            }
        }
    }
}

private fun Exception.codigoHttp(): Int? = (this as? HttpException)?.code()

data class LeadUiState(
    val lead: LeadDetalle? = null,
    /** 403 o 404: el mensaje del servidor, sin nada más para ver. */
    val bloqueo: String? = null,
    val actualizando: Boolean = false,
    val error: Boolean = false,
)

/** La auditoría de una solicitud: solo lectura. */
class LeadViewModel(private val admin: AdminRepository, private val id: Int) : ViewModel() {

    private val _estado = MutableStateFlow(LeadUiState())
    val estado: StateFlow<LeadUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    private var trabajo: Job? = null
    private var vistaUnaVez = false

    init {
        pedir()
    }

    fun cargar() {
        _estado.update { it.copy(error = false) }
        pedir()
    }

    /** Al volver: la persona pudo revocar su consentimiento mientras tanto. */
    fun alVolver() {
        if (vistaUnaVez) pedir() else vistaUnaVez = true
    }

    fun actualizar() {
        _estado.update { it.copy(actualizando = true) }
        pedir()
    }

    private fun pedir() {
        trabajo?.cancel()
        trabajo = viewModelScope.launch {
            try {
                val lead = admin.lead(id)
                _estado.value = LeadUiState(lead = lead)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                val mensaje = error.mensajeParaUsuario()
                if (error.codigoHttp() in listOf(403, 404)) {
                    // Los datos de la persona dejan de verse.
                    _estado.value = LeadUiState(bloqueo = mensaje)
                    return@launch
                }
                val lead = _estado.value.lead
                _estado.value = LeadUiState(lead = lead, error = lead == null)
                if (lead != null) _avisos.send(Aviso(mensaje, TipoMensaje.Error))
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaLead>()
                LeadViewModel(app.contenedor.adminRepository, ruta.id)
            }
        }
    }
}
