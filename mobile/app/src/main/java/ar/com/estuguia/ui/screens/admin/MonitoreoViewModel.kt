package ar.com.estuguia.ui.screens.admin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.Monitoreo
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

data class MonitoreoUiState(
    /** `null` hasta la primera respuesta. */
    val datos: Monitoreo? = null,
    /** El elegido; puede estar cargando todavía. */
    val filtro: String = FILTRO_ALERTAS_INICIAL,
    val pagina: Int = 1,
    /** Cambió el filtro o la página y todavía no llegó la lista. */
    val cargando: Boolean = true,
    val actualizando: Boolean = false,
    val error: Boolean = false,
    /** Los formularios «Descartar» abiertos, por id de alerta. */
    val descartes: Map<Int, Descarte> = emptyMap(),
    /** La acción que se está enviando: mientras tanto no se puede tocar otra. */
    val enviando: PedidoAlerta? = null,
)

class MonitoreoViewModel(private val admin: AdminRepository) : ViewModel() {

    private val _estado = MutableStateFlow(MonitoreoUiState())
    val estado: StateFlow<MonitoreoUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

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

    /** Al volver a la pantalla (la primera vez ya cargó `init`). */
    fun alVolver() {
        if (vistaUnaVez) pedir() else vistaUnaVez = true
    }

    /** Deslizar para actualizar. */
    fun actualizar() {
        _estado.update { it.copy(actualizando = true) }
        pedir()
    }

    /** Un chip o la tarjeta de alertas: como el enlace `?filtro=` de la web, va a la página 1. */
    fun elegirFiltro(filtro: String) = ir(filtro, 1)

    fun irAPagina(pagina: Int) = ir(_estado.value.filtro, pagina)

    private fun ir(filtro: String, pagina: Int) {
        val actual = _estado.value
        if (filtro == actual.filtro && pagina == actual.pagina) return
        _estado.update { it.copy(filtro = filtro, pagina = pagina, cargando = true) }
        pedir()
    }

    private fun pedir() {
        trabajo?.cancel()
        val pedido = _estado.value
        trabajo = viewModelScope.launch {
            try {
                val datos = admin.monitoreo(pedido.filtro, pedido.pagina)
                _estado.update {
                    // Si la página ya no existe, el servidor devuelve la más cercana.
                    it.copy(
                        datos = datos,
                        filtro = datos.filtro,
                        pagina = datos.pagina,
                        cargando = false,
                        actualizando = false,
                        error = false,
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                val datos = _estado.value.datos
                _estado.update {
                    // Se sigue viendo la lista anterior: el filtro vuelve a ser el suyo.
                    it.copy(
                        filtro = datos?.filtro ?: it.filtro,
                        pagina = datos?.pagina ?: it.pagina,
                        cargando = false,
                        actualizando = false,
                        error = datos == null,
                    )
                }
                if (datos != null) _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
        }
    }

    fun revisar(id: Int) = enviar(PedidoAlerta(id, AccionAlerta.Revisar))

    /** «Descartar» abre o cierra el formulario del motivo. */
    fun alternarDescarte(id: Int) = _estado.update {
        it.copy(descartes = if (id in it.descartes) it.descartes - id else it.descartes + (id to Descarte()))
    }

    fun escribirMotivo(id: Int, motivo: String) = _estado.update {
        it.copy(descartes = it.descartes + (id to Descarte(motivo.take(LARGO_MOTIVO))))
    }

    /** «Confirmar descarte»: el motivo es obligatorio. */
    fun confirmarDescarte(id: Int) {
        val descarte = _estado.value.descartes[id] ?: return
        if (descarte.motivo.isBlank()) {
            _estado.update {
                it.copy(descartes = it.descartes + (id to descarte.copy(error = MOTIVO_OBLIGATORIO)))
            }
            return
        }
        enviar(PedidoAlerta(id, AccionAlerta.Descartar), descarte.motivo)
    }

    private fun enviar(pedido: PedidoAlerta, motivo: String = "") {
        if (_estado.value.enviando != null) return
        _estado.update { it.copy(enviando = pedido) }
        viewModelScope.launch {
            try {
                // Si otra persona del equipo ya la cerró, llega como aviso.
                val mensaje = admin.cerrarAlerta(pedido.id, pedido.accion.clave, motivo)
                cerrarDescarte(pedido.id)
                _avisos.send(Aviso(mensaje.texto, tipoDe(mensaje)))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                // 404: la alerta ya no existe (en la web es un aviso).
                val yaNoExiste = (error as? HttpException)?.code() == 404
                if (yaNoExiste) cerrarDescarte(pedido.id)
                val tipo = if (yaNoExiste) TipoMensaje.Aviso else TipoMensaje.Error
                _avisos.send(Aviso(error.mensajeParaUsuario(), tipo))
            }
            // Como el redirect de la web, la lista y los contadores se piden
            // de nuevo siempre: aun con un error de red, la acción pudo aplicarse.
            pedir()
            trabajo?.join()
            _estado.update { it.copy(enviando = null) }
        }
    }

    private fun cerrarDescarte(id: Int) = _estado.update { it.copy(descartes = it.descartes - id) }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                MonitoreoViewModel(app.contenedor.adminRepository)
            }
        }
    }
}
