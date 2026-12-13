package ar.com.estuguia.ui.screens.login

import android.util.Patterns
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.repository.AuthRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException

data class LoginUiState(
    val email: String = "",
    val password: String = "",
    val cargando: Boolean = false,
    val error: String? = null,
) {
    val puedeEnviar: Boolean
        get() = email.isNotBlank() && password.isNotEmpty() && !cargando
}

class LoginViewModel(private val authRepository: AuthRepository) : ViewModel() {

    private val _estado = MutableStateFlow(LoginUiState())
    val estado: StateFlow<LoginUiState> = _estado.asStateFlow()

    fun cambiarEmail(valor: String) =
        _estado.update { it.copy(email = valor, error = null) }

    fun cambiarPassword(valor: String) =
        _estado.update { it.copy(password = valor, error = null) }

    /** Si sale bien, la sesión se guarda y la navegación cambia sola. */
    fun ingresar() {
        val actual = _estado.value
        if (!actual.puedeEnviar) return
        if (!Patterns.EMAIL_ADDRESS.matcher(actual.email.trim()).matches()) {
            _estado.update { it.copy(error = "Ingresá un correo electrónico válido.") }
            return
        }
        _estado.update { it.copy(cargando = true, error = null) }
        viewModelScope.launch {
            runCatching { authRepository.login(actual.email, actual.password) }
                .onSuccess { _estado.update { it.copy(cargando = false, password = "") } }
                .onFailure { error ->
                    _estado.update { it.copy(cargando = false, error = error.mensajeLogin()) }
                }
        }
    }

    private fun Throwable.mensajeLogin(): String =
        if (this is HttpException && code() in setOf(400, 401)) {
            "Correo o contraseña incorrectos."
        } else {
            mensajeParaUsuario()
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
