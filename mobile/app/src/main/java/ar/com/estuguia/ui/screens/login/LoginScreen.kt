package ar.com.estuguia.ui.screens.login

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CajaAviso
import ar.com.estuguia.ui.componentes.CampoTexto
import ar.com.estuguia.ui.componentes.PantallaAcceso
import ar.com.estuguia.ui.componentes.PestanaAcceso
import ar.com.estuguia.ui.componentes.Tono
import ar.com.estuguia.ui.theme.EstuGuiaTheme

@Composable
fun LoginScreen(
    onIrARegistro: () -> Unit,
    onExplorarSinCuenta: () -> Unit,
    viewModel: LoginViewModel = viewModel(factory = LoginViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    LoginContenido(
        estado = estado,
        onEmail = viewModel::cambiarEmail,
        onPassword = viewModel::cambiarPassword,
        onIngresar = viewModel::ingresar,
        onIrARegistro = onIrARegistro,
        onExplorarSinCuenta = onExplorarSinCuenta,
    )
}

/** Tarjeta centrada sobre el fondo "cielo", como `cuenta/ingresar.html`. */
@Composable
private fun LoginContenido(
    estado: LoginUiState,
    onEmail: (String) -> Unit,
    onPassword: (String) -> Unit,
    onIngresar: () -> Unit,
    onIrARegistro: () -> Unit,
    onExplorarSinCuenta: () -> Unit,
) {
    val foco = LocalFocusManager.current
    var verPassword by rememberSaveable { mutableStateOf(false) }
    val enviar = {
        foco.clearFocus()
        onIngresar()
    }

    PantallaAcceso(
        titulo = "Iniciá sesión",
        subtitulo = "Qué bueno verte de nuevo.",
        pestana = PestanaAcceso.IniciarSesion,
        onIniciarSesion = {},
        onRegistrarse = onIrARegistro,
        onExplorarSinCuenta = onExplorarSinCuenta,
        habilitado = !estado.cargando,
    ) {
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

@Preview(showBackground = true, heightDp = 900)
@Composable
private fun LoginPreview() {
    EstuGuiaTheme {
        LoginContenido(
            estado = LoginUiState(email = "ana@ejemplo.com", error = "Correo o contraseña incorrectos."),
            onEmail = {},
            onPassword = {},
            onIngresar = {},
            onIrARegistro = {},
            onExplorarSinCuenta = {},
        )
    }
}
