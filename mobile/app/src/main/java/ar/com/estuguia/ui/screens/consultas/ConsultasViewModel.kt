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
import ar.com.estuguia.data.repository.CuentaRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.formato.fechaCorta
import ar.com.estuguia.ui.formato.fechaHora
import ar.com.estuguia.ui.navigation.RutaConsulta
import ar.com.estuguia.ui.screens.fichas.Aviso
import ar.com.estuguia.ui.screens.fichas.Carga
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException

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

private suspend fun <T> pedirCarga(pedir: suspend () -> T): Carga<T> = try {
    Carga.Lista(pedir())
} catch (error: CancellationException) {
    throw error
} catch (error: HttpException) {
    if (error.code() == 404) Carga.NoEncontrada else Carga.Error
} catch (_: Exception) {
    Carga.Error
}

// ---------------------------------------------------------------------
// Listado
// ---------------------------------------------------------------------
data class ConsultasUiState(
    val carga: Carga<List<ConsultaLista>> = Carga.Cargando,
    val actualizando: Boolean = false,
)

class ConsultasViewModel(private val cuenta: CuentaRepository) : ViewModel() {

    private val _estado = MutableStateFlow(ConsultasUiState())
    val estado: StateFlow<ConsultasUiState> = _estado.asStateFlow()

    private var vistaUnaVez = false

    init {
        cargar()
    }

    fun cargar() {
        _estado.update { it.copy(carga = Carga.Cargando) }
        viewModelScope.launch { _estado.update { it.copy(carga = pedirCarga { cuenta.misConsultas() }) } }
    }

    /** Al volver (por ejemplo, desde un hilo): los "sin leer" cambian. */
    fun alVolver() {
        if (vistaUnaVez) actualizar() else vistaUnaVez = true
    }

    fun actualizar(deslizando: Boolean = false) {
        if (deslizando) _estado.update { it.copy(actualizando = true) }
        viewModelScope.launch {
            val carga = pedirCarga { cuenta.misConsultas() }
            _estado.update { estado ->
                // Si falla la red se deja la lista que había.
                val nueva = if (carga is Carga.Lista || estado.carga !is Carga.Lista) carga else estado.carga
                estado.copy(carga = nueva, actualizando = false)
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                ConsultasViewModel(app.contenedor.cuentaRepository)
            }
        }
    }
}

// ---------------------------------------------------------------------
// Hilo
// ---------------------------------------------------------------------
data class HiloUiState(
    val carga: Carga<ConsultaDetalle> = Carga.Cargando,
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
        viewModelScope.launch { _estado.update { it.copy(carga = pedirCarga { cuenta.consulta(id) }) } }
    }

    /** Al volver a la pantalla, como recargar la página de la web. */
    fun alVolver() {
        if (vistaUnaVez) actualizar() else vistaUnaVez = true
    }

    fun actualizar(deslizando: Boolean = false) {
        if (deslizando) _estado.update { it.copy(actualizando = true) }
        viewModelScope.launch {
            val carga = pedirCarga { cuenta.consulta(id) }
            _estado.update { estado ->
                val nueva = if (carga is Carga.Lista || estado.carga !is Carga.Lista) carga else estado.carga
                estado.copy(carga = nueva, actualizando = false)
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
