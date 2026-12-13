package ar.com.estuguia.ui.screens.login

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CajaAviso
import ar.com.estuguia.ui.componentes.CampoTexto
import ar.com.estuguia.ui.componentes.Isotipo
import ar.com.estuguia.ui.componentes.PestanasSegmentadas
import ar.com.estuguia.ui.componentes.TarjetaEstuGuia
import ar.com.estuguia.ui.componentes.Tono
import ar.com.estuguia.ui.componentes.fondoCielo
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.EstuGuiaTheme

@Composable
fun LoginScreen(viewModel: LoginViewModel = viewModel(factory = LoginViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    LoginContenido(
        estado = estado,
        onEmail = viewModel::cambiarEmail,
        onPassword = viewModel::cambiarPassword,
        onIngresar = viewModel::ingresar,
    )
}

/** Tarjeta centrada sobre el fondo "cielo", como `cuenta/ingresar.html`. */
@Composable
private fun LoginContenido(
    estado: LoginUiState,
    onEmail: (String) -> Unit,
    onPassword: (String) -> Unit,
    onIngresar: () -> Unit,
) {
    val foco = LocalFocusManager.current
    var verPassword by rememberSaveable { mutableStateOf(false) }
    // El registro desde la app llega en el Bloque 2.
    var avisoRegistro by rememberSaveable { mutableStateOf(false) }
    val enviar = {
        foco.clearFocus()
        onIngresar()
    }

    Box(Modifier.fillMaxSize().background(Color.White)) {
        Box(
            Modifier
                .fillMaxWidth()
                .height(320.dp)
                .alpha(0.7f)
                .fondoCielo(),
        )
        Column(
            modifier = Modifier
                .fillMaxSize()
                .systemBarsPadding()
                .imePadding()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 40.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            TarjetaEstuGuia(grande = true, modifier = Modifier.widthIn(max = 448.dp).fillMaxWidth()) {
                Column(
                    modifier = Modifier.padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Isotipo(tamanio = 48.dp)
                    Spacer(Modifier.height(16.dp))
                    Text(
                        "Iniciá sesión",
                        style = MaterialTheme.typography.headlineSmall,
                        color = EstuColores.Slate900,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        "Qué bueno verte de nuevo.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = EstuColores.Slate500,
                        textAlign = TextAlign.Center,
                    )
                    Spacer(Modifier.height(24.dp))
                    PestanasSegmentadas(
                        opciones = listOf(
                            "Iniciar sesión" to null,
                            "Registrarse" to { avisoRegistro = true },
                        ),
                        elegida = 0,
                    )
                    Spacer(Modifier.height(24.dp))

                    if (avisoRegistro) {
                        CajaAviso(
                            "Muy pronto vas a poder crear tu cuenta desde la app. Mientras tanto, registrate en la web de EstuGuía.",
                            tono = Tono.Marca,
                            icono = Icons.Outlined.Info,
                            modifier = Modifier.fillMaxWidth(),
                        )
                        Spacer(Modifier.height(16.dp))
                    }
                    if (estado.error != null) {
                        CajaAviso(
                            estado.error,
                            tono = Tono.Error,
                            icono = Icons.Outlined.ErrorOutline,
                            modifier = Modifier.fillMaxWidth(),
                        )
                        Spacer(Modifier.height(16.dp))
                    }

                    CampoTexto(
                        etiqueta = "Correo electrónico",
                        valor = estado.email,
                        onValor = onEmail,
                        placeholder = "nombre@ejemplo.com",
                        habilitado = !estado.cargando,
                        opcionesTeclado = KeyboardOptions(
                            keyboardType = KeyboardType.Email,
                            imeAction = ImeAction.Next,
                        ),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(16.dp))
                    CampoTexto(
                        etiqueta = "Contraseña",
                        valor = estado.password,
                        onValor = onPassword,
                        placeholder = "Tu contraseña",
                        habilitado = !estado.cargando,
                        transformacion = if (verPassword) {
                            VisualTransformation.None
                        } else {
                            PasswordVisualTransformation()
                        },
                        iconoFin = {
                            IconButton(onClick = { verPassword = !verPassword }) {
                                Icon(
                                    if (verPassword) Icons.Outlined.VisibilityOff else Icons.Outlined.Visibility,
                                    contentDescription = if (verPassword) "Ocultar contraseña" else "Mostrar contraseña",
                                )
                            }
                        },
                        opcionesTeclado = KeyboardOptions(
                            keyboardType = KeyboardType.Password,
                            imeAction = ImeAction.Done,
                        ),
                        accionesTeclado = KeyboardActions(onDone = { enviar() }),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(24.dp))
                    BotonPrincipal(
                        texto = "Ingresar",
                        onClick = enviar,
                        habilitado = estado.puedeEnviar,
                        cargando = estado.cargando,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
        }
    }
}

@Preview(showBackground = true, heightDp = 800)
@Composable
private fun LoginPreview() {
    EstuGuiaTheme {
        LoginContenido(
            estado = LoginUiState(email = "ana@ejemplo.com", error = "Correo o contraseña incorrectos."),
            onEmail = {},
            onPassword = {},
            onIngresar = {},
        )
    }
}
