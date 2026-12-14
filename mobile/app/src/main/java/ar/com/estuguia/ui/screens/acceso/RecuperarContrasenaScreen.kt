package ar.com.estuguia.ui.screens.acceso

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.erroresDeCampo
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CajaAviso
import ar.com.estuguia.ui.componentes.CampoTexto
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.Tono
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.EstuGuiaTheme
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

data class RecuperarUiState(
    val email: String = "",
    val errorEmail: String? = null,
    /** Sin conexión o error del servidor. */
    val error: String? = null,
    val enviando: Boolean = false,
)

/**
 * `cuenta/recuperar.html`: pide el enlace para elegir una contraseña nueva.
 * El correo trae un enlace a la página `cuenta/restablecer/…` de la web,
 * que se abre en el navegador.
 */
class RecuperarContrasenaViewModel(private val authRepository: AuthRepository) : ViewModel() {

    private val _estado = MutableStateFlow(RecuperarUiState())
    val estado: StateFlow<RecuperarUiState> = _estado.asStateFlow()

    /** El pedido salió: como la web, mensaje y vuelta al login. */
    private val _enviado = Channel<String>(Channel.BUFFERED)
    val enviado: Flow<String> = _enviado.receiveAsFlow()

    fun cambiarEmail(valor: String) = _estado.update { it.copy(email = valor, errorEmail = null, error = null) }

    fun enviar() {
        val actual = _estado.value
        if (actual.enviando) return
        val errorEmail = validarEmailRecuperacion(actual.email)
        if (errorEmail != null) {
            _estado.update { it.copy(errorEmail = errorEmail, error = null) }
            return
        }
        _estado.update { it.copy(enviando = true, errorEmail = null, error = null) }
        viewModelScope.launch {
            try {
                authRepository.recuperarContrasena(actual.email)
                _estado.update { it.copy(enviando = false) }
                _enviado.send(MENSAJE_RECUPERACION_ENVIADA)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                val delCampo = (error as? HttpException)
                    ?.takeIf { it.code() == 400 }
                    ?.erroresDeCampo()
                    ?.get("email")
                _estado.update {
                    it.copy(
                        enviando = false,
                        errorEmail = delCampo,
                        error = if (delCampo == null) error.mensajeParaUsuario() else null,
                    )
                }
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                RecuperarContrasenaViewModel(app.contenedor.authRepository)
            }
        }
    }
}

@Composable
fun RecuperarContrasenaScreen(
    onVolver: () -> Unit,
    viewModel: RecuperarContrasenaViewModel = viewModel(factory = RecuperarContrasenaViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val mensajero = LocalMensajero.current
    LaunchedEffect(viewModel) {
        viewModel.enviado.collect { mensaje ->
            mensajero.mostrar(mensaje)
            onVolver()
        }
    }
    RecuperarContenido(estado, viewModel::cambiarEmail, viewModel::enviar, onVolver)
}

@Composable
private fun RecuperarContenido(
    estado: RecuperarUiState,
    onEmail: (String) -> Unit,
    onEnviar: () -> Unit,
    onVolver: () -> Unit,
) {
    val foco = LocalFocusManager.current
    val enviar = {
        foco.clearFocus()
        onEnviar()
    }
    TarjetaAcceso {
        Text("Recuperá tu contraseña", style = MaterialTheme.typography.headlineSmall, color = EstuColores.Slate900)
        Spacer(Modifier.height(4.dp))
        Text(
            "Te enviamos un enlace por email para elegir una contraseña nueva.",
            style = MaterialTheme.typography.bodySmall,
            color = EstuColores.Slate400,
            fontWeight = FontWeight.Medium,
        )
        Spacer(Modifier.height(24.dp))
        if (estado.error != null) {
            CajaAviso(estado.error, tono = Tono.Error, icono = Icons.Outlined.ErrorOutline, modifier = Modifier.fillMaxWidth())
            Spacer(Modifier.height(16.dp))
        }
        CampoTexto(
            etiqueta = "Email de tu cuenta",
            valor = estado.email,
            onValor = onEmail,
            placeholder = "nombre@ejemplo.com",
            error = estado.errorEmail,
            habilitado = !estado.enviando,
            opcionesTeclado = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Send),
            accionesTeclado = KeyboardActions(onSend = { enviar() }),
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(16.dp))
        BotonPrincipal(
            texto = "Enviar enlace",
            onClick = enviar,
            cargando = estado.enviando,
            icono = null,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(8.dp))
        TextButton(onClick = onVolver, enabled = !estado.enviando, modifier = Modifier.fillMaxWidth()) {
            Text(
                "← Volver a iniciar sesión",
                style = MaterialTheme.typography.bodySmall,
                fontWeight = FontWeight.SemiBold,
                color = EstuColores.Slate400,
            )
        }
    }
}

@Preview(showBackground = true, heightDp = 700)
@Composable
private fun RecuperarPreview() {
    EstuGuiaTheme {
        RecuperarContenido(
            estado = RecuperarUiState(email = "ana@", errorEmail = MENSAJE_EMAIL_DJANGO),
            onEmail = {},
            onEnviar = {},
            onVolver = {},
        )
    }
}
