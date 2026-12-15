package ar.com.estuguia.ui.screens.favoritos

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.Favorito
import ar.com.estuguia.data.model.Solicitud
import ar.com.estuguia.data.repository.CuentaRepository
import ar.com.estuguia.data.repository.MisFavoritos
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

data class FavoritosUiState(
    val datos: MisFavoritos? = null,
    val cargando: Boolean = true,
    val actualizando: Boolean = false,
    val error: Boolean = false,
    /** Fila con una acción en curso ([claveFavorito] o [claveSolicitud]). */
    val ocupado: String? = null,
    /** Solicitud que pidió confirmar "Revocar permiso". */
    val confirmarRevocar: Solicitud? = null,
)

/** Mensajes de `web/views_favoritos.py`. */
fun avisoQuitado(carrera: String) = Aviso("Quitaste «$carrera» de tus favoritos.", TipoMensaje.Exito)

fun avisoRevocado(revocado: Boolean) = if (revocado) {
    Aviso(
        "Revocaste el permiso: no vamos a compartir más tus datos con el instituto por esta " +
            "solicitud y, si ya se los habíamos enviado, le pedimos que deje de usarlos.",
        TipoMensaje.Exito,
    )
} else {
    Aviso("Ese permiso ya estaba revocado.", TipoMensaje.Exito)
}

fun claveFavorito(favorito: Favorito) = "favorito-${favorito.id}"

fun claveSolicitud(solicitud: Solicitud) = "solicitud-${solicitud.id}"

const val CONFIRMAR_REVOCAR = "¿Revocar el permiso para compartir tus datos con este instituto?"

class FavoritosViewModel(private val cuenta: CuentaRepository) : ViewModel() {

    private val _estado = MutableStateFlow(FavoritosUiState())
    val estado: StateFlow<FavoritosUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    init {
        cargar()
    }

    /** Carga inicial o "Reintentar". */
    fun cargar() {
        _estado.update { it.copy(cargando = it.datos == null, error = false) }
        pedir()
    }

    private var vistaUnaVez = false

    /** Al volver a la pantalla (la primera vez ya cargó `init`). */
    fun alVolver() {
        if (vistaUnaVez) actualizar() else vistaUnaVez = true
    }

    /** Deslizar para actualizar o volver a la pantalla. */
    fun actualizar(deslizando: Boolean = false) {
        if (deslizando) _estado.update { it.copy(actualizando = true) }
        pedir()
    }

    private fun pedir() {
        viewModelScope.launch {
            try {
                val datos = cuenta.misFavoritos()
                _estado.update { it.copy(datos = datos, cargando = false, actualizando = false, error = false) }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                val hayDatos = _estado.value.datos != null
                _estado.update { it.copy(cargando = false, actualizando = false, error = !hayDatos) }
                if (hayDatos) _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
        }
    }

    fun quitar(favorito: Favorito) {
        if (_estado.value.ocupado != null) return
        _estado.update { it.copy(ocupado = claveFavorito(favorito)) }
        viewModelScope.launch {
            try {
                cuenta.quitarFavorito(favorito.carrera.id)
                _avisos.send(avisoQuitado(favorito.carrera.nombre))
                pedir()
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(ocupado = null) }
            }
        }
    }

    fun pedirRevocar(solicitud: Solicitud) = _estado.update { it.copy(confirmarRevocar = solicitud) }

    fun cancelarRevocar() = _estado.update { it.copy(confirmarRevocar = null) }

    fun revocar() {
        val solicitud = _estado.value.confirmarRevocar ?: return
        _estado.update { it.copy(confirmarRevocar = null, ocupado = claveSolicitud(solicitud)) }
        viewModelScope.launch {
            try {
                val respuesta = cuenta.revocar(solicitud.id)
                _avisos.send(avisoRevocado(respuesta.revocado))
                pedir()
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(ocupado = null) }
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                FavoritosViewModel(app.contenedor.cuentaRepository)
            }
        }
    }
}
