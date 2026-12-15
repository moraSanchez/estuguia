package ar.com.estuguia.ui.screens.acceso

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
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
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.data.repository.IngresoConGoogle
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CajaAviso
import ar.com.estuguia.ui.componentes.Casilla
import ar.com.estuguia.ui.componentes.Tono
import ar.com.estuguia.ui.screens.registro.textoTerminos
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.EstuGuiaTheme
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class UnPasoMasUiState(
    /** Correo de la cuenta de Google; vacío si ya no hay nada pendiente. */
    val email: String = "",
    val declaraMayor18: Boolean = false,
    val aceptaTerminos: Boolean = false,
    val faltantes: DeclaracionesFaltantes = DeclaracionesFaltantes(),
    val error: String? = null,
    val enviando: Boolean = false,
)

/**
 * `cuenta/registrarse_google.html`: cuenta nueva con Google, pide las dos
 * declaraciones antes de crearla. El ID token queda en
 * [AuthRepository.googlePendiente] (no viaja en la ruta).
 */
class UnPasoMasViewModel(private val authRepository: AuthRepository) : ViewModel() {

    private val _estado = MutableStateFlow(UnPasoMasUiState(email = authRepository.googlePendiente?.email.orEmpty()))
    val estado: StateFlow<UnPasoMasUiState> = _estado.asStateFlow()

    /** Como la web sin datos de Google en la sesión: vuelve al login. */
    val sinPendiente: Boolean get() = authRepository.googlePendiente == null && !_estado.value.enviando

    fun cambiarMayor18(valor: Boolean) = _estado.update {
        it.copy(declaraMayor18 = valor, faltantes = it.faltantes.copy(mayor18 = null), error = null)
    }

    fun cambiarTerminos(valor: Boolean) = _estado.update {
        it.copy(aceptaTerminos = valor, faltantes = it.faltantes.copy(terminos = null), error = null)
    }

    /** Si sale bien, la sesión se guarda y la navegación va al perfil. */
    fun crearCuenta() {
        val actual = _estado.value
        if (actual.enviando) return
        val pendiente = authRepository.googlePendiente ?: return
        val faltantes = validarDeclaraciones(actual.declaraMayor18, actual.aceptaTerminos)
        if (!faltantes.ok) {
            _estado.update { it.copy(faltantes = faltantes, error = null) }
            return
        }
        _estado.update { it.copy(enviando = true, error = null) }
        viewModelScope.launch {
            try {
                val resultado = authRepository.ingresarConGoogle(
                    idToken = pendiente.idToken,
                    email = pendiente.email,
                    declaraMayor18 = true,
                    aceptaTerminos = true,
                )
                val error = (resultado as? IngresoConGoogle.Error)?.mensaje
                _estado.update { it.copy(enviando = false, error = error) }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _estado.update { it.copy(enviando = false, error = error.mensajeParaUsuario()) }
            }
        }
    }

    /** «Cancelar»: no se crea la cuenta. */
    fun cancelar() = authRepository.olvidarGooglePendiente()

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                UnPasoMasViewModel(app.contenedor.authRepository)
            }
        }
    }
}

@Composable
fun UnPasoMasScreen(
    onCancelar: () -> Unit,
    viewModel: UnPasoMasViewModel = viewModel(factory = UnPasoMasViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    // Sin cuenta de Google pendiente (por ejemplo, la app se cerró) no hay
    // nada que confirmar: vuelve al login, como la web.
    LaunchedEffect(Unit) { if (viewModel.sinPendiente) onCancelar() }
    UnPasoMasContenido(
        estado = estado,
        onMayor18 = viewModel::cambiarMayor18,
        onTerminos = viewModel::cambiarTerminos,
        onCrear = viewModel::crearCuenta,
        onCancelar = {
            viewModel.cancelar()
            onCancelar()
        },
    )
}

@Composable
private fun UnPasoMasContenido(
    estado: UnPasoMasUiState,
    onMayor18: (Boolean) -> Unit,
    onTerminos: (Boolean) -> Unit,
    onCrear: () -> Unit,
    onCancelar: () -> Unit,
    terminos: AnnotatedString = textoTerminos(),
) {
    val habilitado = !estado.enviando
    TarjetaAcceso {
        Text("Un paso más", style = MaterialTheme.typography.headlineSmall, color = EstuColores.Slate900)
        Spacer(Modifier.height(4.dp))
        Text(
            buildAnnotatedString {
                append("Vas a crear tu cuenta con ")
                withStyle(SpanStyle(color = EstuColores.Slate600, fontWeight = FontWeight.Bold)) { append(estado.email) }
                append(". Antes, confirmá estos datos:")
            },
            style = MaterialTheme.typography.bodySmall,
            color = EstuColores.Slate400,
            fontWeight = FontWeight.Medium,
        )
        Spacer(Modifier.height(24.dp))
        if (estado.error != null) {
            CajaAviso(estado.error, tono = Tono.Error, icono = Icons.Outlined.ErrorOutline, modifier = Modifier.fillMaxWidth())
            Spacer(Modifier.height(16.dp))
        }
        Casilla(
            texto = AnnotatedString("Declaro tener 18 años cumplidos"),
            marcada = estado.declaraMayor18,
            onCambio = onMayor18,
            error = estado.faltantes.mayor18,
            habilitada = habilitado,
            modifier = Modifier.fillMaxWidth(),
        )
        Casilla(
            texto = terminos,
            marcada = estado.aceptaTerminos,
            onCambio = onTerminos,
            error = estado.faltantes.terminos,
            habilitada = habilitado,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(16.dp))
        BotonPrincipal(
            texto = "Crear mi cuenta",
            onClick = onCrear,
            cargando = estado.enviando,
            icono = null,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(8.dp))
        TextButton(onClick = onCancelar, enabled = habilitado, modifier = Modifier.fillMaxWidth()) {
            Text(
                "Cancelar",
                style = MaterialTheme.typography.bodySmall,
                fontWeight = FontWeight.SemiBold,
                color = EstuColores.Slate400,
            )
        }
    }
}

@Preview(showBackground = true, heightDp = 700)
@Composable
private fun UnPasoMasPreview() {
    EstuGuiaTheme {
        UnPasoMasContenido(
            estado = UnPasoMasUiState(
                email = "sol@gmail.com",
                faltantes = DeclaracionesFaltantes(terminos = MENSAJE_TERMINOS),
            ),
            onMayor18 = {},
            onTerminos = {},
            onCrear = {},
            onCancelar = {},
            terminos = AnnotatedString("Acepto los Términos y Condiciones y la Política de privacidad"),
        )
    }
}
