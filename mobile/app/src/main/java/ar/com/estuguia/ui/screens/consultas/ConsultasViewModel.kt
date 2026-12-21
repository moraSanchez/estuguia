package ar.com.estuguia.ui.screens.consultas

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.toRoute
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.erroresDeCampo
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.ConsultaDetalle
import ar.com.estuguia.data.model.ConsultaLista
import ar.com.estuguia.data.model.EstadoLead
import ar.com.estuguia.data.model.NotificacionComunidad
import ar.com.estuguia.data.repository.ComunidadRepository
import ar.com.estuguia.data.repository.CuentaRepository
import ar.com.estuguia.data.repository.PerfilRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.formato.fechaCorta
import ar.com.estuguia.ui.formato.fechaHora
import ar.com.estuguia.ui.navigation.RutaConsulta
import ar.com.estuguia.ui.navigation.RutaConsultas
import ar.com.estuguia.ui.screens.comunidad.NOTIFICACION_NO_DISPONIBLE
import ar.com.estuguia.ui.screens.comunidad.TODAS_LEIDAS
import ar.com.estuguia.ui.screens.comunidad.conLeidas
import ar.com.estuguia.ui.screens.fichas.Aviso
import ar.com.estuguia.ui.screens.fichas.Carga
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException
import java.io.IOException

/** `services.LARGO_MAXIMO_MENSAJE` del backend. */
const val LARGO_MAXIMO_MENSAJE = 2000

const val CONFIRMAR_CERRAR = "¿Cerrar esta consulta? Ni vos ni el instituto van a poder escribir más mensajes."

/** Como `consultas.js`: no se envía un mensaje vacío. */
fun puedeEnviar(texto: String): Boolean = texto.isNotBlank() && texto.length <= LARGO_MAXIMO_MENSAJE

/** Qué hay al pie del hilo en vez de la caja (`mis_consultas.html`). */
sealed interface PieHilo {
    data object Caja : PieHilo
    data class Revocado(val texto: String) : PieHilo

    /** [carreraId]: la ficha para volver a consultar, si sigue publicada. */
    data class Cerrado(val texto: String, val carreraId: Int?) : PieHilo
    data class SinEntregar(val texto: String) : PieHilo
}

fun pieHilo(consulta: ConsultaDetalle): PieHilo = when {
    consulta.hiloAbierto -> PieHilo.Caja
    consulta.estado == EstadoLead.REVOCADO -> PieHilo.Revocado(
        "Revocaste el permiso${consulta.revocadoEn?.let { " el ${fechaCorta(it)}" } ?: ""}. " +
            "La conversación quedó bloqueada y el instituto ya no puede ver tus datos.",
    )
    consulta.estado == EstadoLead.CERRADO -> PieHilo.Cerrado(
        "Cerraste esta consulta${consulta.cerradoEn?.let { " el ${fechaCorta(it)}" } ?: ""}. " +
            if (consulta.carrera.publicada) {
                "Si necesitás algo más, podés hacer una consulta nueva."
            } else {
                "La carrera ya no está publicada."
            },
        carreraId = consulta.carrera.id.takeIf { consulta.carrera.publicada },
    )
    else -> PieHilo.SinEntregar(
        "Todavía no pudimos entregar tu solicitud al instituto. La reintentamos y, cuando la " +
            "reciba, vas a poder conversar acá.",
    )
}

/** Nota al final de los mensajes según si el instituto abrió la consulta. */
fun notaDelInstituto(consulta: ConsultaDetalle): String? = when (consulta.estado) {
    EstadoLead.ENVIADO -> "El instituto todavía no abrió tu consulta. Cuando responda, te avisamos por correo."
    EstadoLead.VISTO -> "El instituto vio tu consulta${consulta.vistoEn?.let { " el ${fechaHora(it)}" } ?: ""}."
    else -> null
}

fun avisoCerrada(cerrada: Boolean) = Aviso(
    if (cerrada) "Cerraste la consulta." else "Esa consulta ya estaba cerrada.",
    TipoMensaje.Exito,
)

/** Por qué no se pudo abrir la pantalla cuando no fue la conexión. */
data class Falla(
    val mensaje: String,
    /** El servidor no lo permite: a las cuentas de instituto las atiende la web. */
    val sinPermiso: Boolean = false,
)

/** Null si no hubo respuesta del servidor: ahí sí es la conexión. */
fun fallaDe(error: Exception): Falla? = when (error) {
    is IOException -> null
    else -> Falla(error.mensajeParaUsuario(), sinPermiso = (error as? HttpException)?.code() == 403)
}

private data class Pedido<T>(val carga: Carga<T>, val falla: Falla? = null)

private suspend fun <T> pedirCarga(pedir: suspend () -> T): Pedido<T> = try {
    Pedido(Carga.Lista(pedir()))
} catch (error: CancellationException) {
    throw error
} catch (error: Exception) {
    if (error is HttpException && error.code() == 404) {
        Pedido(Carga.NoEncontrada)
    } else {
        Pedido(Carga.Error, fallaDe(error))
    }
}

// ---------------------------------------------------------------------
// Listado
// ---------------------------------------------------------------------
/** Pestañas de «Mis consultas», como `?seccion=` del sitio. */
enum class SeccionBandeja { Institutos, Comunidad }

data class ConsultasUiState(
    val carga: Carga<List<ConsultaLista>> = Carga.Cargando,
    /** Con [Carga.Error]: null si fue la conexión. */
    val falla: Falla? = null,
    val actualizando: Boolean = false,
    val seccion: SeccionBandeja = SeccionBandeja.Institutos,
    /** Notificaciones de la comunidad; `null` mientras cargan. */
    val notificaciones: List<NotificacionComunidad>? = null,
    val errorNotificaciones: Boolean = false,
)

/** Puntos rojos de las pestañas: los mismos números de la barra (vienen en el perfil). */
data class SinLeerBandeja(val institutos: Int = 0, val comunidad: Int = 0)

class ConsultasViewModel(
    private val cuenta: CuentaRepository,
    private val comunidad: ComunidadRepository,
    private val perfil: PerfilRepository,
    comunidadPrimero: Boolean = false,
) : ViewModel() {

    private val _estado = MutableStateFlow(
        ConsultasUiState(seccion = if (comunidadPrimero) SeccionBandeja.Comunidad else SeccionBandeja.Institutos),
    )
    val estado: StateFlow<ConsultasUiState> = _estado.asStateFlow()

    val sinLeer: StateFlow<SinLeerBandeja> = perfil.resumen
        .map { SinLeerBandeja(it?.consultasSinLeer ?: 0, it?.comunidadSinLeer ?: 0) }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), SinLeerBandeja())

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    /** Se tocó una notificación: la pestaña Comunidad abre su publicación. */
    private val _abrirComunidad = Channel<Unit>(Channel.BUFFERED)
    val abrirComunidad: Flow<Unit> = _abrirComunidad.receiveAsFlow()

    private var vistaUnaVez = false

    init {
        cargar()
        if (comunidadPrimero) cargarNotificaciones()
    }

    fun elegirSeccion(seccion: SeccionBandeja) {
        if (seccion == _estado.value.seccion) return
        _estado.update { it.copy(seccion = seccion) }
        if (seccion == SeccionBandeja.Comunidad) cargarNotificaciones()
    }

    fun cargarNotificaciones() {
        _estado.update { it.copy(errorNotificaciones = false) }
        viewModelScope.launch {
            try {
                val pagina = comunidad.notificaciones()
                _estado.update { it.copy(notificaciones = pagina.results) }
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                // Si ya había una lista, se deja.
                _estado.update { it.copy(errorNotificaciones = it.notificaciones == null) }
            } finally {
                _estado.update { it.copy(actualizando = false) }
            }
            perfil.actualizar()
        }
    }

    /** Como tocarla en el sitio: la marca leída y abre la publicación en Comunidad. */
    fun abrirNotificacion(notificacion: NotificacionComunidad) {
        viewModelScope.launch {
            try {
                comunidad.marcarLeida(notificacion.id)
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                // 404: la respuesta o la publicación ya no está a la vista.
                val texto = if (error.code() == 404) NOTIFICACION_NO_DISPONIBLE else error.mensajeParaUsuario()
                _avisos.send(Aviso(texto, TipoMensaje.Error))
                if (error.code() == 404) cargarNotificaciones()
                return@launch
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
                return@launch
            }
            _estado.update { it.copy(notificaciones = conLeidas(it.notificaciones, notificacion.publicacionId)) }
            comunidad.abrirPublicacion(notificacion.publicacionId)
            _abrirComunidad.send(Unit)
            perfil.actualizar()
        }
    }

    fun marcarTodasLeidas() {
        viewModelScope.launch {
            try {
                comunidad.marcarTodasLeidas()
                _estado.update { it.copy(notificaciones = conLeidas(it.notificaciones)) }
                _avisos.send(Aviso(TODAS_LEIDAS, TipoMensaje.Exito))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
            perfil.actualizar()
        }
    }

    fun cargar() {
        _estado.update { it.copy(carga = Carga.Cargando) }
        viewModelScope.launch {
            val pedido = pedirCarga { cuenta.misConsultas() }
            _estado.update { it.copy(carga = pedido.carga, falla = pedido.falla) }
        }
    }

    /** Al volver (por ejemplo, desde un hilo): los "sin leer" cambian. */
    fun alVolver() {
        if (vistaUnaVez) actualizar() else vistaUnaVez = true
    }

    fun actualizar(deslizando: Boolean = false) {
        if (deslizando) _estado.update { it.copy(actualizando = true) }
        if (_estado.value.seccion == SeccionBandeja.Comunidad) {
            cargarNotificaciones()
            return
        }
        viewModelScope.launch {
            val (carga, falla) = pedirCarga { cuenta.misConsultas() }
            _estado.update { estado ->
                // Si falla la red se deja la lista que había.
                val nueva = if (carga is Carga.Lista || estado.carga !is Carga.Lista) carga else estado.carga
                estado.copy(carga = nueva, falla = falla, actualizando = false)
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaConsultas>()
                ConsultasViewModel(
                    app.contenedor.cuentaRepository,
                    app.contenedor.comunidadRepository,
                    app.contenedor.perfilRepository,
                    comunidadPrimero = ruta.comunidad,
                )
            }
        }
    }
}

// ---------------------------------------------------------------------
// Hilo
// ---------------------------------------------------------------------
data class HiloUiState(
    val carga: Carga<ConsultaDetalle> = Carga.Cargando,
    /** Con [Carga.Error]: null si fue la conexión. */
    val falla: Falla? = null,
    val actualizando: Boolean = false,
    /** Lo que se está escribiendo; se conserva si el envío falla. */
    val texto: String = "",
    val enviando: Boolean = false,
    val confirmarCerrar: Boolean = false,
    val cerrando: Boolean = false,
)

class HiloViewModel(
    private val cuenta: CuentaRepository,
    private val id: Int,
) : ViewModel() {

    private val _estado = MutableStateFlow(HiloUiState())
    val estado: StateFlow<HiloUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    private var vistaUnaVez = false

    init {
        cargar()
    }

    fun cargar() {
        _estado.update { it.copy(carga = Carga.Cargando) }
        viewModelScope.launch {
            val pedido = pedirCarga { cuenta.consulta(id) }
            _estado.update { it.copy(carga = pedido.carga, falla = pedido.falla) }
        }
    }

    /** Al volver a la pantalla, como recargar la página de la web. */
    fun alVolver() {
        if (vistaUnaVez) actualizar() else vistaUnaVez = true
    }

    fun actualizar(deslizando: Boolean = false) {
        if (deslizando) _estado.update { it.copy(actualizando = true) }
        viewModelScope.launch {
            val (carga, falla) = pedirCarga { cuenta.consulta(id) }
            _estado.update { estado ->
                val nueva = if (carga is Carga.Lista || estado.carga !is Carga.Lista) carga else estado.carga
                estado.copy(carga = nueva, falla = falla, actualizando = false)
            }
        }
    }

    fun cambiarTexto(texto: String) = _estado.update { it.copy(texto = texto.take(LARGO_MAXIMO_MENSAJE)) }

    fun enviar() {
        val estado = _estado.value
        if (estado.enviando || !puedeEnviar(estado.texto)) return
        _estado.update { it.copy(enviando = true) }
        viewModelScope.launch {
            try {
                val hilo = cuenta.enviarMensaje(id, estado.texto)
                _estado.update { it.copy(carga = Carga.Lista(hilo), texto = "") }
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                val detalle = if (error.code() == 400) error.erroresDeCampo().values.firstOrNull() else null
                _avisos.send(Aviso(detalle ?: error.mensajeParaUsuario(), TipoMensaje.Error))
                // Como la web, que vuelve a mostrar el hilo con el estado nuevo.
                if (detalle != null) actualizar()
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(enviando = false) }
            }
        }
    }

    fun pedirCerrar() = _estado.update { it.copy(confirmarCerrar = true) }

    fun cancelarCerrar() = _estado.update { it.copy(confirmarCerrar = false) }

    fun cerrar() {
        if (_estado.value.cerrando) return
        _estado.update { it.copy(confirmarCerrar = false, cerrando = true) }
        viewModelScope.launch {
            try {
                val respuesta = cuenta.cerrar(id)
                _estado.update { it.copy(carga = Carga.Lista(respuesta.consulta)) }
                _avisos.send(avisoCerrada(respuesta.cerrada))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(cerrando = false) }
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaConsulta>()
                HiloViewModel(app.contenedor.cuentaRepository, ruta.id)
            }
        }
    }
}
