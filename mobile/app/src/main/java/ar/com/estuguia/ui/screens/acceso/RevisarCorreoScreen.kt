package ar.com.estuguia.ui.screens.acceso

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.Inbox
import androidx.compose.material.icons.outlined.MarkEmailRead
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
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
import ar.com.estuguia.ui.componentes.BotonSecundario
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.EstuGuiaTheme
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class RevisarCorreoUiState(
    /** Segundos hasta poder pedir otro correo; 0 = se puede. */
    val faltan: Int = 0,
    val enviando: Boolean = false,
) {
    val puedeReenviar: Boolean get() = faltan <= 0 && !enviando
}

/**
 * «Revisá tu correo» después de registrarse o de pedir otro enlace. Como
 * `activacion.html`, el botón espera [AvisoActivacion.esperaSegundos]
 * antes de permitir otro pedido.
 */
class RevisarCorreoViewModel(
    private val authRepository: AuthRepository,
    private val email: String,
    esperaInicial: Int,
) : ViewModel() {

    private val _estado = MutableStateFlow(RevisarCorreoUiState())
    val estado: StateFlow<RevisarCorreoUiState> = _estado.asStateFlow()

    private val _mensajes = Channel<Pair<String, TipoMensaje>>(Channel.BUFFERED)
    val mensajes: Flow<Pair<String, TipoMensaje>> = _mensajes.receiveAsFlow()

    private var espera: Job? = null

    init {
        esperar(esperaInicial)
    }

    fun reenviar() {
        if (!_estado.value.puedeReenviar) return
        _estado.update { it.copy(enviando = true) }
        viewModelScope.launch {
            try {
                val reenvio = authRepository.reenviarActivacion(email)
                _estado.update { it.copy(enviando = false) }
                _mensajes.send(reenvio.detail to if (reenvio.limitado) TipoMensaje.Aviso else TipoMensaje.Exito)
                esperar(reenvio.esperaSegundos)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _estado.update { it.copy(enviando = false) }
                _mensajes.send(error.mensajeParaUsuario() to TipoMensaje.Error)
            }
        }
    }

    private fun esperar(segundos: Int) {
        espera?.cancel()
        espera = viewModelScope.launch {
            for (faltan in segundos downTo 1) {
                _estado.update { it.copy(faltan = faltan) }
                delay(1_000)
            }
            _estado.update { it.copy(faltan = 0) }
        }
    }

    companion object {
        fun factory(aviso: AvisoActivacion) = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                RevisarCorreoViewModel(app.contenedor.authRepository, aviso.email, aviso.esperaSegundos)
            }
        }
    }
}

@Composable
fun RevisarCorreoScreen(
    aviso: AvisoActivacion,
    onIniciarSesion: () -> Unit,
    viewModel: RevisarCorreoViewModel = viewModel(key = aviso.email, factory = RevisarCorreoViewModel.factory(aviso)),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val mensajero = LocalMensajero.current
    LaunchedEffect(viewModel) {
        viewModel.mensajes.collect { (texto, tipo) -> mensajero.mostrar(texto, tipo) }
    }
    RevisarCorreoContenido(aviso, estado, onReenviar = viewModel::reenviar, onIniciarSesion = onIniciarSesion)
}

@Composable
private fun RevisarCorreoContenido(
    aviso: AvisoActivacion,
    estado: RevisarCorreoUiState,
    onReenviar: () -> Unit,
    onIniciarSesion: () -> Unit,
) {
    TarjetaAcceso(alineacion = Alignment.CenterHorizontally) {
        Box(
            Modifier
                .size(56.dp)
                .background(EstuColores.Brand50, MaterialTheme.shapes.large),
            contentAlignment = Alignment.Center,
        ) {
            Icon(Icons.Outlined.MarkEmailRead, contentDescription = null, tint = EstuColores.Brand600, modifier = Modifier.size(28.dp))
        }
        Spacer(Modifier.height(16.dp))
        Text(
            "Revisá tu bandeja de entrada para activar tu cuenta",
            style = MaterialTheme.typography.headlineSmall,
            color = EstuColores.Slate900,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(8.dp))
        Text(
            buildAnnotatedString {
                append("Te mandamos un enlace")
                if (aviso.email.isNotBlank()) {
                    append(" a ")
                    withStyle(SpanStyle(color = EstuColores.Slate900, fontWeight = FontWeight.Bold)) { append(aviso.email) }
                }
                append(". Abrilo desde tu celular o tu computadora para activar la cuenta e ingresar.")
            },
            style = MaterialTheme.typography.bodyMedium,
            color = EstuColores.Slate600,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(20.dp))
        Column(
            Modifier
                .fillMaxWidth()
                .background(EstuColores.Slate50, MaterialTheme.shapes.large)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            ItemAviso(Icons.Outlined.Schedule, "El enlace vale por ${aviso.validezHoras} horas.")
            ItemAviso(Icons.Outlined.Inbox, "Si no lo ves, revisá Spam o Promociones.")
        }
        Spacer(Modifier.height(24.dp))
        BotonSecundario(
            texto = textoBotonReenvio(estado.faltan),
            onClick = onReenviar,
            icono = Icons.AutoMirrored.Outlined.Send,
            habilitado = estado.puedeReenviar,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(24.dp))
        TextoConEnlace(
            texto = "¿Ya activaste tu cuenta?",
            enlace = "Iniciá sesión",
            onEnlace = onIniciarSesion,
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

@Composable
private fun ItemAviso(icono: ImageVector, texto: String) {
    Row(verticalAlignment = Alignment.Top) {
        Icon(icono, contentDescription = null, tint = EstuColores.Slate400, modifier = Modifier.size(16.dp))
        Spacer(Modifier.width(8.dp))
        Text(texto, style = MaterialTheme.typography.bodySmall, color = EstuColores.Slate600)
    }
}

@Preview(showBackground = true, heightDp = 800)
@Composable
private fun RevisarCorreoPreview() {
    EstuGuiaTheme {
        RevisarCorreoContenido(
            aviso = AvisoActivacion("ana@ejemplo.com"),
            estado = RevisarCorreoUiState(faltan = 42),
            onReenviar = {},
            onIniciarSesion = {},
        )
    }
}
