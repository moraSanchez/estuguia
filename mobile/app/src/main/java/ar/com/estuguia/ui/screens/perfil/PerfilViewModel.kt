package ar.com.estuguia.ui.screens.perfil

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.repository.AuthRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class PerfilUiState(
    /** `false` mientras se lee DataStore. */
    val listo: Boolean = false,
    /** `null` si explora sin cuenta. */
    val nombre: String? = null,
    val email: String = "",
    val cerrandoSesion: Boolean = false,
)

class PerfilViewModel(private val authRepository: AuthRepository) : ViewModel() {

    private val cerrando = MutableStateFlow(false)

    val estado: StateFlow<PerfilUiState> =
        combine(authRepository.sesion, cerrando.asStateFlow()) { sesion, cerrandoAhora ->
            PerfilUiState(
                listo = true,
                nombre = sesion?.nombre,
                email = sesion?.email.orEmpty(),
                cerrandoSesion = cerrandoAhora,
            )
        }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), PerfilUiState())

    /** Al borrarse la sesión, la navegación vuelve sola al login. */
    fun cerrarSesion() {
        if (cerrando.value) return
        cerrando.value = true
        viewModelScope.launch {
            try {
                authRepository.logout()
            } finally {
                cerrando.value = false
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                PerfilViewModel(app.contenedor.authRepository)
            }
        }
    }
}
