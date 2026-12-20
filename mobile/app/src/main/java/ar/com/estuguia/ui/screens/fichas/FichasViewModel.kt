package ar.com.estuguia.ui.screens.fichas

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
import ar.com.estuguia.data.model.CarreraFicha
import ar.com.estuguia.data.model.EstadoLead
import ar.com.estuguia.data.model.InstitutoFicha
import ar.com.estuguia.data.model.SolicitudCreada
import ar.com.estuguia.data.repository.FichasRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.navigation.RutaFichaCarrera
import ar.com.estuguia.ui.navigation.RutaFichaInstituto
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

/** Aviso para mostrar después de una acción, como `messages` de Django. */
data class Aviso(val texto: String, val tipo: TipoMensaje)

/** Carga de una ficha: primero cargando, después la ficha, 404 o error. */
sealed interface Carga<out T> {
    data object Cargando : Carga<Nothing>
    data object NoEncontrada : Carga<Nothing>
    data object Error : Carga<Nothing>
    data class Lista<T>(val dato: T) : Carga<T>
}

private suspend fun <T> cargarFicha(pedir: suspend () -> T): Carga<T> = try {
    Carga.Lista(pedir())
} catch (error: CancellationException) {
    throw error
} catch (error: HttpException) {
    if (error.code() == 404) Carga.NoEncontrada else Carga.Error
} catch (_: Exception) {
    Carga.Error
}

const val MENSAJE_PEDIR_INGRESO = "Ingresá o creá tu cuenta para guardar carreras y pedir información."

/** Mensajes de `web/views_favoritos.py` después de pedir información. */
fun avisoSolicitud(respuesta: SolicitudCreada, instituto: String): Aviso = when {
    respuesta.lead.estado == EstadoLead.ERROR_ENVIO -> Aviso(
        "Guardamos tu solicitud, pero no pudimos enviarla al instituto en este momento. " +
            "La vamos a reintentar y podés ver su estado en «Mis favoritos».",
        TipoMensaje.Aviso,
    )
    respuesta.creado -> Aviso(
        "Listo: le enviamos tus datos a $instituto para que te contacte. Vas a ver su respuesta " +
            "en «Mis consultas» y podés revocar el permiso desde «Mis favoritos».",
        TipoMensaje.Exito,
    )
    else -> Aviso("Ya pediste información sobre esta carrera.", TipoMensaje.Exito)
}

fun avisoFavorito(guardada: Boolean, carrera: String): Aviso = Aviso(
    if (guardada) "Guardaste «$carrera»." else "Quitaste «$carrera» de tus favoritos.",
    TipoMensaje.Exito,
)

data class FichaCarreraUiState(
    val carga: Carga<CarreraFicha> = Carga.Cargando,
    val guardando: Boolean = false,
    val enviando: Boolean = false,
    val consulta: String = "",
    val consentimiento: Boolean = false,
)

class FichaCarreraViewModel(
    private val fichas: FichasRepository,
    private val id: Int,
) : ViewModel() {

    private val _estado = MutableStateFlow(FichaCarreraUiState())
    val estado: StateFlow<FichaCarreraUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    private var vistaUnaVez = false
    private var recarga: Job? = null

    init {
        cargar()
    }

    fun cargar() {
        _estado.update { it.copy(carga = Carga.Cargando) }
        viewModelScope.launch {
            val carga = cargarFicha { fichas.carrera(id) }
            _estado.update { it.copy(carga = carga) }
        }
    }

    /** Al volver a la pantalla, como recargar la página de la web. */
    fun alVolver() {
        if (vistaUnaVez) recargarSinAviso() else vistaUnaVez = true
    }

    /**
     * Vuelve a pedir la ficha (al volver a la pantalla o del login) para
     * saber si está guardada o tiene una solicitud activa. Si falla la
     * red, deja la que había.
     */
    fun recargarSinAviso() {
        // Mientras se guarda o se envía, la respuesta ya trae lo nuevo.
        if (_estado.value.guardando || _estado.value.enviando) return
        recarga?.cancel()
        recarga = viewModelScope.launch {
            val carga = cargarFicha { fichas.carrera(id) }
            if (carga is Carga.Lista) _estado.update { it.copy(carga = carga) }
        }
    }

    private fun actualizarCarrera(cambio: (CarreraFicha) -> CarreraFicha) = _estado.update { estado ->
        val carga = estado.carga
        if (carga is Carga.Lista) estado.copy(carga = Carga.Lista(cambio(carga.dato))) else estado
    }

    fun alternarFavorito() {
        val carrera = (_estado.value.carga as? Carga.Lista)?.dato ?: return
        if (_estado.value.guardando) return
        recarga?.cancel()
        _estado.update { it.copy(guardando = true) }
        viewModelScope.launch {
            try {
                val guardada = fichas.cambiarFavorito(id, guardar = !carrera.esFavorita)
                actualizarCarrera { it.copy(esFavorita = guardada) }
                _avisos.send(avisoFavorito(guardada, carrera.nombre))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(guardando = false) }
            }
        }
    }

    fun cambiarConsulta(texto: String) = _estado.update { it.copy(consulta = texto.take(LARGO_CONSULTA)) }

    fun cambiarConsentimiento(valor: Boolean) = _estado.update { it.copy(consentimiento = valor) }

    fun solicitarInformacion() {
        val estado = _estado.value
        val carrera = (estado.carga as? Carga.Lista)?.dato ?: return
        if (estado.enviando || !estado.consentimiento) return
        recarga?.cancel()
        _estado.update { it.copy(enviando = true) }
        viewModelScope.launch {
            try {
                val respuesta = fichas.solicitarInformacion(id, estado.consulta)
                actualizarCarrera { it.copy(leadActivo = respuesta.lead) }
                _estado.update { it.copy(consulta = "", consentimiento = false) }
                _avisos.send(avisoSolicitud(respuesta, carrera.instituto.nombre))
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                val detalle = if (error.code() == 400) error.erroresDeCampo().values.firstOrNull() else null
                _avisos.send(Aviso(detalle ?: error.mensajeParaUsuario(), TipoMensaje.Error))
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(enviando = false) }
            }
        }
    }

    companion object {
        /** `maxlength` del campo de la web. */
        const val LARGO_CONSULTA = 2000

        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaFichaCarrera>()
                FichaCarreraViewModel(app.contenedor.fichasRepository, ruta.id)
            }
        }
    }
}

class FichaInstitutoViewModel(
    private val fichas: FichasRepository,
    private val id: Int,
) : ViewModel() {

    private val _carga = MutableStateFlow<Carga<InstitutoFicha>>(Carga.Cargando)
    val carga: StateFlow<Carga<InstitutoFicha>> = _carga.asStateFlow()

    init {
        cargar()
    }

    fun cargar() {
        _carga.value = Carga.Cargando
        viewModelScope.launch { _carga.value = cargarFicha { fichas.instituto(id) } }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaFichaInstituto>()
                FichaInstitutoViewModel(app.contenedor.fichasRepository, ruta.id)
            }
        }
    }
}
