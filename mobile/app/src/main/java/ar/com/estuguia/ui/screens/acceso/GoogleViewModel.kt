package ar.com.estuguia.ui.screens.acceso

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.google.CuentaGoogle
import ar.com.estuguia.data.google.IngresoGoogle
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.data.repository.IngresoConGoogle
import ar.com.estuguia.ui.componentes.TipoMensaje
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow

sealed interface EventoGoogle {
    /** Como los `messages` de la web en el ingreso con Google. */
    data class Mensaje(val texto: String, val tipo: TipoMensaje) : EventoGoogle

    /** Cuenta nueva: faltan las declaraciones. */
    data object UnPasoMas : EventoGoogle
}

/**
 * Botón «Continuar con Google» del login y el registro. La pantalla abre
 * el selector de cuentas (necesita la Activity) y pasa el resultado a
 * [usar], que lo manda a `POST auth/google/`.
 */
class GoogleViewModel(private val authRepository: AuthRepository) : ViewModel() {

    private val _cargando = MutableStateFlow(false)
    val cargando: StateFlow<Boolean> = _cargando.asStateFlow()

    private val _eventos = Channel<EventoGoogle>(Channel.BUFFERED)
    val eventos: Flow<EventoGoogle> = _eventos.receiveAsFlow()

    suspend fun usar(cuenta: CuentaGoogle) {
        when (cuenta) {
            CuentaGoogle.Cancelada ->
                _eventos.send(EventoGoogle.Mensaje(IngresoGoogle.MENSAJE_CANCELADO, TipoMensaje.Aviso))
            is CuentaGoogle.Fallo -> _eventos.send(EventoGoogle.Mensaje(cuenta.mensaje, TipoMensaje.Error))
            is CuentaGoogle.Elegida -> ingresar(cuenta)
        }
    }

    private suspend fun ingresar(cuenta: CuentaGoogle.Elegida) {
        if (_cargando.value) return
        _cargando.value = true
        try {
            when (val resultado = authRepository.ingresarConGoogle(cuenta.idToken, cuenta.email)) {
                IngresoConGoogle.Listo -> Unit // la navegación cambia sola
                IngresoConGoogle.FaltanDeclaraciones -> _eventos.send(EventoGoogle.UnPasoMas)
                is IngresoConGoogle.Error -> _eventos.send(EventoGoogle.Mensaje(resultado.mensaje, TipoMensaje.Error))
            }
        } catch (error: CancellationException) {
            throw error
        } catch (error: Exception) {
            _eventos.send(EventoGoogle.Mensaje(error.mensajeParaUsuario(), TipoMensaje.Error))
        } finally {
            _cargando.value = false
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                GoogleViewModel(app.contenedor.authRepository)
            }
        }
    }
}
