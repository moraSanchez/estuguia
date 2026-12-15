package ar.com.estuguia.ui.screens.admin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.FuentesMonitoreo
import ar.com.estuguia.data.model.MensajePanel
import ar.com.estuguia.data.model.Monitoreo
import ar.com.estuguia.data.repository.AdminRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.screens.fichas.Aviso
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.coroutineScope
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
    /** Llega siempre junto con [datos]. */
    val fuentes: FuentesMonitoreo? = null,
    /** El filtro elegido de las fuentes; vacío son todas. */
    val estadoFuentes: String = "",
    val paginaFuentes: Int = 1,
    val cargandoFuentes: Boolean = true,
    val actualizando: Boolean = false,
    val error: Boolean = false,
    /** Los formularios «Descartar» abiertos, por id de alerta. */
    val descartes: Map<Int, Descarte> = emptyMap(),
    /** La acción que se está enviando: mientras tanto no se puede tocar otra. */
    val enviando: PedidoMonitoreo? = null,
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
        _estado.update { it.copy(cargando = true, cargandoFuentes = true, error = false) }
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

    /** Un chip o una tarjeta de fuentes: como el enlace `?fuentes=` de la web. */
    fun elegirEstadoFuentes(estado: String) = irAFuentes(estado, 1)

    fun irAPaginaFuentes(pagina: Int) = irAFuentes(_estado.value.estadoFuentes, pagina)

    private fun irAFuentes(estado: String, pagina: Int) {
        val actual = _estado.value
        if (estado == actual.estadoFuentes && pagina == actual.paginaFuentes) return
        _estado.update { it.copy(estadoFuentes = estado, paginaFuentes = pagina, cargandoFuentes = true) }
        pedir()
    }

    /** Las alertas y las fuentes se piden juntas, como la página de la web. */
    private fun pedir() {
        trabajo?.cancel()
        val pedido = _estado.value
        trabajo = viewModelScope.launch {
            try {
                val (datos, fuentes) = coroutineScope {
                    val alertas = async { admin.monitoreo(pedido.filtro, pedido.pagina) }
                    val sitios = async { admin.fuentes(pedido.estadoFuentes, pedido.paginaFuentes) }
                    alertas.await() to sitios.await()
                }
                _estado.update {
                    // Si la página ya no existe, el servidor devuelve la más cercana.
                    it.copy(
                        datos = datos,
                        filtro = datos.filtro,
                        pagina = datos.pagina,
                        cargando = false,
                        fuentes = fuentes,
                        estadoFuentes = fuentes.estado,
                        paginaFuentes = fuentes.pagina,
                        cargandoFuentes = false,
                        actualizando = false,
                        error = false,
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                val datos = _estado.value.datos
                _estado.update {
                    // Se siguen viendo las listas anteriores: los filtros vuelven a ser los suyos.
                    it.copy(
                        filtro = datos?.filtro ?: it.filtro,
                        pagina = datos?.pagina ?: it.pagina,
                        cargando = false,
                        estadoFuentes = it.fuentes?.estado ?: it.estadoFuentes,
                        paginaFuentes = it.fuentes?.pagina ?: it.paginaFuentes,
                        cargandoFuentes = false,
                        actualizando = false,
                        error = datos == null,
                    )
                }
                if (datos != null) _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
        }
    }

    fun revisar(id: Int) = cerrar(PedidoAlerta(id, AccionAlerta.Revisar))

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
        cerrar(PedidoAlerta(id, AccionAlerta.Descartar), descarte.motivo)
    }

    private fun cerrar(pedido: PedidoAlerta, motivo: String = "") =
        enviar(pedido, alTerminar = { cerrarDescarte(pedido.id) }) {
            admin.cerrarAlerta(pedido.id, pedido.accion.clave, motivo)
        }

    /** «Chequear ahora»: el servidor consulta el sitio y puede tardar. */
    fun chequear(id: Int) = enviar(PedidoChequeo(id)) { admin.chequearFuente(id) }

    /** «Importar sitios de institutos». */
    fun importar() = enviar(PedidoImportar) { admin.importarSitios() }

    /** Envía una acción por vez. [alTerminar] no corre si hay que reintentar. */
    private fun enviar(
        pedido: PedidoMonitoreo,
        alTerminar: () -> Unit = {},
        accion: suspend () -> MensajePanel,
    ) {
        if (_estado.value.enviando != null) return
        _estado.update { it.copy(enviando = pedido) }
        viewModelScope.launch {
            try {
                // Si otra persona del equipo ya cerró la alerta, llega como aviso.
                val mensaje = accion()
                alTerminar()
                _avisos.send(Aviso(mensaje.texto, tipoDe(mensaje)))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                // 404: la alerta o la fuente ya no está (en la web es un aviso).
                val yaNoExiste = (error as? HttpException)?.code() == 404
                if (yaNoExiste) alTerminar()
                val tipo = if (yaNoExiste) TipoMensaje.Aviso else TipoMensaje.Error
                _avisos.send(Aviso(error.mensajeParaUsuario(), tipo))
            }
            // Como el redirect de la web, las listas y los contadores se piden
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
