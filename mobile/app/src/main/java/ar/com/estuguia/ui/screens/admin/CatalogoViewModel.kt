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
import ar.com.estuguia.data.model.MensajePanel
import ar.com.estuguia.data.model.RevisionCatalogo
import ar.com.estuguia.data.repository.AdminRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.navigation.RutaCatalogo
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

/** Qué se está publicando: la fila [id] o, si es null, la selección. */
data class PublicacionEnCurso(val id: Int?)

data class CatalogoUiState(
    /** `null` hasta la primera respuesta. */
    val datos: RevisionCatalogo? = null,
    /** Los elegidos; pueden estar cargando todavía. */
    val filtros: FiltrosCatalogo = FiltrosCatalogo(),
    /** Lo escrito en el buscador, aunque no se haya buscado. */
    val textoBuscador: String = "",
    val seleccion: Set<Int> = emptySet(),
    val cargando: Boolean = true,
    val actualizando: Boolean = false,
    val error: Boolean = false,
    /** Mientras se publica no se puede tocar otra. */
    val enviando: PublicacionEnCurso? = null,
    /** Varios mensajes juntos: se muestran hasta que los cierren. */
    val mensajes: List<MensajePanel> = emptyList(),
)

class CatalogoViewModel(
    private val admin: AdminRepository,
    filtrosIniciales: FiltrosCatalogo,
) : ViewModel() {

    private val _estado = MutableStateFlow(CatalogoUiState(filtros = filtrosIniciales))
    val estado: StateFlow<CatalogoUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    /** Los de la lista que se está viendo, por si falla el próximo pedido. */
    private var aplicados = filtrosIniciales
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

    /** Al volver a la pantalla, por ejemplo desde el editor de la web. */
    fun alVolver() {
        if (vistaUnaVez) pedir() else vistaUnaVez = true
    }

    /** Deslizar para actualizar. */
    fun actualizar() {
        _estado.update { it.copy(actualizando = true) }
        pedir()
    }

    fun cambiarBuscador(texto: String) = _estado.update { it.copy(textoBuscador = texto) }

    /** Los chips conservan la búsqueda aplicada, como sus enlaces en la web. */
    fun elegirEstado(estado: String) = ir(_estado.value.filtros.copy(estado = estado, pagina = 1))

    // Buscar, ordenar y «Solo faltan datos» envían el mismo formulario.
    fun buscar() = ir(formulario())

    fun elegirOrden(orden: String) = ir(formulario().copy(orden = orden))

    fun cambiarIncompletas(incompletas: Boolean) = ir(formulario().copy(incompletas = incompletas))

    private fun formulario() = _estado.value.run { filtros.copy(texto = textoBuscador.trim(), pagina = 1) }

    fun limpiarBuscador() {
        cambiarBuscador("")
        buscar()
    }

    /** Una tarjeta empieza de cero: sin búsqueda ni orden. */
    fun abrirTarjeta(filtros: FiltrosCatalogo) {
        cambiarBuscador("")
        ir(filtros)
    }

    fun irAPagina(pagina: Int) = ir(_estado.value.filtros.copy(pagina = pagina))

    private fun ir(filtros: FiltrosCatalogo) {
        if (filtros == _estado.value.filtros) return
        _estado.update { it.copy(filtros = filtros, cargando = true) }
        pedir()
    }

    private fun pedir() {
        trabajo?.cancel()
        val pedido = _estado.value.filtros
        trabajo = viewModelScope.launch {
            try {
                val datos = admin.catalogo(pedido)
                // Si la página ya no existe, el servidor devuelve la más cercana.
                val recibidos = pedido.copy(orden = datos.orden, pagina = datos.pagina)
                val cambioDeLista = recibidos != aplicados
                aplicados = recibidos
                _estado.update {
                    it.copy(
                        datos = datos,
                        filtros = recibidos,
                        // Nunca queda marcada una carrera que no está a la vista.
                        seleccion = if (cambioDeLista) {
                            emptySet()
                        } else {
                            it.seleccion intersect seleccionables(datos.carreras)
                        },
                        cargando = false,
                        actualizando = false,
                        error = false,
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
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
        if (it.enviando != null) it else it.copy(seleccion = if (marcada) it.seleccion + id else it.seleccion - id)
    }

    /** La casilla del encabezado: las de esta página. */
    fun marcarTodas(marcadas: Boolean) = _estado.update {
        if (it.enviando != null) return@update it
        it.copy(seleccion = if (marcadas) seleccionables(it.datos?.carreras.orEmpty()) else emptySet())
    }

    /** "Publicar" de una fila: solo esa, aunque haya otras marcadas. */
    fun publicarUna(id: Int) = publicar(PublicacionEnCurso(id), listOf(id))

    fun publicarSeleccion() {
        // Mientras llega otra lista, la selección es de la anterior.
        if (_estado.value.cargando) return
        publicar(PublicacionEnCurso(null), _estado.value.seleccion.toList())
    }

    private fun publicar(envio: PublicacionEnCurso, ids: List<Int>) {
        if (_estado.value.enviando != null || ids.isEmpty()) return
        _estado.update { it.copy(enviando = envio) }
        viewModelScope.launch {
            try {
                val mensajes = admin.publicarCarreras(ids)
                _estado.update { it.copy(seleccion = emptySet()) }
                if (mensajes.size > 1) {
                    _estado.update { it.copy(mensajes = mensajes) }
                } else {
                    mensajes.forEach { _avisos.send(Aviso(it.texto, tipoDe(it))) }
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
            // Se recarga siempre: aun con un error de red pudo publicarse.
            pedir()
            trabajo?.join()
            _estado.update { it.copy(enviando = null) }
        }
    }

    fun cerrarMensajes() = _estado.update { it.copy(mensajes = emptyList()) }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaCatalogo>()
                CatalogoViewModel(
                    app.contenedor.adminRepository,
                    FiltrosCatalogo(estado = ruta.estado, incompletas = ruta.incompletas),
                )
            }
        }
    }
}

internal fun tipoDe(mensaje: MensajePanel): TipoMensaje =
    if (mensaje.nivel == "exito") TipoMensaje.Exito else TipoMensaje.Aviso
