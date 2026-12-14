package ar.com.estuguia.ui.screens.login

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.Reenvio
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.ui.screens.acceso.ErrorDeIngreso
import ar.com.estuguia.ui.screens.acceso.MENSAJE_EMAIL_INVALIDO
import ar.com.estuguia.ui.screens.acceso.esEmailValido
import ar.com.estuguia.ui.screens.acceso.leerErrorDeLogin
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

data class LoginUiState(
    val email: String = "",
    val password: String = "",
    /** «Mantener sesión iniciada»: marcada guarda la sesión en el teléfono. */
    val recordar: Boolean = true,
    val cargando: Boolean = false,
    val error: String? = null,
    /** Correo de una cuenta que todavía no activó (caja ámbar con reenvío). */
    val emailPendiente: String? = null,
    val reenviando: Boolean = false,
    /** El reenvío falló (sin conexión, servidor). */
    val errorReenvio: String? = null,
) {
    val puedeEnviar: Boolean
        get() = email.isNotBlank() && password.isNotEmpty() && !cargando
}

class LoginViewModel(private val authRepository: AuthRepository) : ViewModel() {

    private val _estado = MutableStateFlow(LoginUiState())
    val estado: StateFlow<LoginUiState> = _estado.asStateFlow()

    /** Respuesta del reenvío: la pantalla va a «Revisá tu correo». */
    private val _reenvios = Channel<Pair<String, Reenvio>>(Channel.BUFFERED)
    val reenvios: Flow<Pair<String, Reenvio>> = _reenvios.receiveAsFlow()

    fun cambiarEmail(valor: String) =
        _estado.update { it.copy(email = valor, error = null, emailPendiente = null, errorReenvio = null) }

    fun cambiarPassword(valor: String) =
        _estado.update { it.copy(password = valor, error = null, emailPendiente = null, errorReenvio = null) }

    fun cambiarRecordar(valor: Boolean) = _estado.update { it.copy(recordar = valor) }

    /** Si sale bien, la sesión se guarda y la navegación cambia sola. */
    fun ingresar() {
        val actual = _estado.value
        if (!actual.puedeEnviar) return
        if (!esEmailValido(actual.email)) {
            _estado.update { it.copy(error = MENSAJE_EMAIL_INVALIDO, emailPendiente = null) }
            return
        }
        _estado.update { it.copy(cargando = true, error = null, emailPendiente = null) }
        viewModelScope.launch {
            try {
                authRepository.login(actual.email, actual.password, recordar = actual.recordar)
                _estado.update { it.copy(cargando = false, password = "") }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                val leido = error.errorDeLogin(actual.email)
                _estado.update {
                    it.copy(cargando = false, error = leido.mensaje, emailPendiente = leido.emailPendiente)
                }
            }
        }
    }

    /** «Reenviar el correo de activación» de la caja ámbar. */
    fun reenviarActivacion() {
        val email = _estado.value.emailPendiente ?: return
        if (_estado.value.reenviando) return
        _estado.update { it.copy(reenviando = true, errorReenvio = null) }
        viewModelScope.launch {
            try {
                val respuesta = authRepository.reenviarActivacion(email)
                _estado.update { it.copy(reenviando = false) }
                _reenvios.send(email to respuesta)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _estado.update { it.copy(reenviando = false, errorReenvio = error.mensajeParaUsuario()) }
            }
        }
    }

    private fun Exception.errorDeLogin(email: String): ErrorDeIngreso {
        val http = this as? HttpException
        val cuerpo = http?.let {
            try {
                it.response()?.errorBody()?.string()
            } catch (_: Exception) {
                null
            }
        }
        return http?.let { leerErrorDeLogin(it.code(), cuerpo, email) } ?: ErrorDeIngreso(mensajeParaUsuario())
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                LoginViewModel(app.contenedor.authRepository)
            }
        }
    }
}
