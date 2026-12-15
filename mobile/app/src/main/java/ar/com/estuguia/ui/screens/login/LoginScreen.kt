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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.AnnotatedString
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
import ar.com.estuguia.ui.componentes.Casilla
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.PantallaAcceso
import ar.com.estuguia.ui.componentes.PestanaAcceso
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.componentes.Tono
import ar.com.estuguia.ui.screens.acceso.AvisoActivacion
import ar.com.estuguia.ui.screens.acceso.CajaCuentaPendiente
import ar.com.estuguia.ui.screens.acceso.SeccionGoogle
import ar.com.estuguia.ui.screens.acceso.TextoConEnlace
import ar.com.estuguia.ui.theme.EstuGuiaTheme

@Composable
fun LoginScreen(
    onIrARegistro: () -> Unit,
    onExplorarSinCuenta: () -> Unit,
    onRecuperarContrasena: () -> Unit,
    /** Después de reenviar la activación: «Revisá tu correo» con ese correo. */
    onRevisarCorreo: (AvisoActivacion) -> Unit,
    onUnPasoMas: () -> Unit,
    viewModel: LoginViewModel = viewModel(factory = LoginViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val mensajero = LocalMensajero.current
    LaunchedEffect(viewModel) {
        viewModel.reenvios.collect { (email, reenvio) ->
            // Como `reenviar_activacion` de la web: mensaje y «Revisá tu correo».
            mensajero.mostrar(reenvio.detail, if (reenvio.limitado) TipoMensaje.Aviso else TipoMensaje.Exito)
            onRevisarCorreo(AvisoActivacion(email, esperaSegundos = reenvio.esperaSegundos))
        }
    }
    LoginContenido(
        estado = estado,
        onEmail = viewModel::cambiarEmail,
        onPassword = viewModel::cambiarPassword,
        onRecordar = viewModel::cambiarRecordar,
        onIngresar = viewModel::ingresar,
        onReenviar = viewModel::reenviarActivacion,
        onRecuperarContrasena = onRecuperarContrasena,
        onIrARegistro = onIrARegistro,
        onExplorarSinCuenta = onExplorarSinCuenta,
        google = { habilitado -> SeccionGoogle(enRegistro = false, habilitado = habilitado, onUnPasoMas = onUnPasoMas) },
    )
}

/** Tarjeta centrada sobre el fondo "cielo", como `cuenta/ingresar.html`. */
@Composable
private fun LoginContenido(
    estado: LoginUiState,
    onEmail: (String) -> Unit,
    onPassword: (String) -> Unit,
    onRecordar: (Boolean) -> Unit,
    onIngresar: () -> Unit,
    onReenviar: () -> Unit,
    onRecuperarContrasena: () -> Unit,
    onIrARegistro: () -> Unit,
    onExplorarSinCuenta: () -> Unit,
    google: @Composable (habilitado: Boolean) -> Unit = {},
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
        if (estado.emailPendiente != null) {
            CajaCuentaPendiente(
                email = estado.emailPendiente,
                enRegistro = false,
                reenviando = estado.reenviando,
                onReenviar = onReenviar,
                modifier = Modifier.fillMaxWidth(),
            )
            if (estado.errorReenvio != null) {
                Spacer(Modifier.height(8.dp))
                CajaAviso(
                    estado.errorReenvio,
                    tono = Tono.Error,
                    icono = Icons.Outlined.ErrorOutline,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            Spacer(Modifier.height(16.dp))
        } else if (estado.error != null) {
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
            accionEtiqueta = {
                TextoConEnlace(
                    texto = "",
                    enlace = "¿Olvidaste tu contraseña?",
                    onEnlace = onRecuperarContrasena,
                    habilitado = !estado.cargando,
                )
            },
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(12.dp))
        Casilla(
            texto = AnnotatedString("Mantener sesión iniciada"),
            marcada = estado.recordar,
            onCambio = onRecordar,
            habilitada = !estado.cargando,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(16.dp))
        BotonPrincipal(
            texto = "Ingresar",
            onClick = enviar,
            habilitado = estado.puedeEnviar,
            cargando = estado.cargando,
            modifier = Modifier.fillMaxWidth(),
        )

        google(!estado.cargando)

        Spacer(Modifier.height(24.dp))
        TextoConEnlace(
            texto = "¿Todavía no tenés cuenta?",
            enlace = "Registrate gratis",
            onEnlace = onIrARegistro,
            habilitado = !estado.cargando,
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

@Preview(showBackground = true, heightDp = 900)
@Composable
private fun LoginPreview() {
    EstuGuiaTheme {
        LoginContenido(
            estado = LoginUiState(email = "ana@ejemplo.com", emailPendiente = "ana@ejemplo.com"),
            onEmail = {},
            onPassword = {},
            onRecordar = {},
            onIngresar = {},
            onReenviar = {},
            onRecuperarContrasena = {},
            onIrARegistro = {},
            onExplorarSinCuenta = {},
        )
    }
}
