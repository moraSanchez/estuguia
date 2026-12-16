package ar.com.estuguia.ui.screens.registro

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextLinkStyles
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withLink
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CajaAviso
import ar.com.estuguia.ui.componentes.CampoTexto
import ar.com.estuguia.ui.componentes.Casilla
import ar.com.estuguia.ui.componentes.DocumentoLegal
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.ModalLegal
import ar.com.estuguia.ui.componentes.PantallaAcceso
import ar.com.estuguia.ui.componentes.PestanaAcceso
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.componentes.Tono
import ar.com.estuguia.ui.screens.acceso.AvisoActivacion
import ar.com.estuguia.ui.screens.acceso.CajaCuentaPendiente
import ar.com.estuguia.ui.screens.acceso.SeccionGoogle
import ar.com.estuguia.ui.screens.acceso.TextoConEnlace
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.EstuGuiaTheme

@Composable
fun RegistroScreen(
    onIrALogin: () -> Unit,
    onExplorarSinCuenta: () -> Unit,
    /** Cuenta creada o reenvío pedido: «Revisá tu correo» con ese correo. */
    onRevisarCorreo: (AvisoActivacion) -> Unit,
    onUnPasoMas: () -> Unit,
    viewModel: RegistroViewModel = viewModel(factory = RegistroViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val mensajero = LocalMensajero.current
    LaunchedEffect(viewModel) {
        viewModel.eventos.collect { evento ->
            when (evento) {
                is EventoRegistro.CuentaCreada -> onRevisarCorreo(evento.aviso)
                is EventoRegistro.Reenviado -> {
                    val tipo = if (evento.reenvio.limitado) TipoMensaje.Aviso else TipoMensaje.Exito
                    mensajero.mostrar(evento.reenvio.detail, tipo)
                    onRevisarCorreo(AvisoActivacion(evento.email, esperaSegundos = evento.reenvio.esperaSegundos))
                }
            }
        }
    }
    RegistroContenido(
        estado = estado,
        onTexto = viewModel::cambiarTexto,
        onCasilla = viewModel::cambiarCasilla,
        onCrearCuenta = viewModel::crearCuenta,
        onReenviar = viewModel::reenviarActivacion,
        onIrALogin = onIrALogin,
        onExplorarSinCuenta = onExplorarSinCuenta,
        google = { habilitado -> SeccionGoogle(enRegistro = true, habilitado = habilitado, onUnPasoMas = onUnPasoMas) },
    )
}

/** Formulario de registro, como `cuenta/ingresar.html` en modo registro. */
@Composable
private fun RegistroContenido(
    estado: RegistroUiState,
    onTexto: (CampoRegistro, String) -> Unit,
    onCasilla: (CampoRegistro, Boolean) -> Unit,
    onCrearCuenta: () -> Unit,
    onReenviar: () -> Unit,
    onIrALogin: () -> Unit,
    onExplorarSinCuenta: () -> Unit,
    google: @Composable (habilitado: Boolean) -> Unit = {},
) {
    val foco = LocalFocusManager.current
    var verPassword by rememberSaveable { mutableStateOf(false) }
    val habilitado = !estado.cargando
    val datos = estado.datos
    val enviar = {
        foco.clearFocus()
        onCrearCuenta()
    }

    PantallaAcceso(
        titulo = "Creá tu cuenta",
        subtitulo = "Hacé el test vocacional y participá en la comunidad.",
        pestana = PestanaAcceso.Registrarse,
        onIniciarSesion = onIrALogin,
        onRegistrarse = {},
        onExplorarSinCuenta = onExplorarSinCuenta,
        habilitado = habilitado,
    ) {
        if (estado.emailPendiente != null) {
            CajaCuentaPendiente(
                email = estado.emailPendiente,
                enRegistro = true,
                reenviando = estado.reenviando,
                onReenviar = onReenviar,
                modifier = Modifier.fillMaxWidth(),
            )
            Spacer(Modifier.height(16.dp))
        }
        if (estado.errorGeneral != null) {
            CajaAviso(
                estado.errorGeneral,
                tono = Tono.Error,
                icono = Icons.Outlined.ErrorOutline,
                modifier = Modifier.fillMaxWidth(),
            )
            Spacer(Modifier.height(16.dp))
        }

        val opcionesNombre = KeyboardOptions(
            capitalization = KeyboardCapitalization.Words,
            imeAction = ImeAction.Next,
        )
        CampoTexto(
            etiqueta = "Nombre",
            valor = datos.nombre,
            onValor = { onTexto(CampoRegistro.Nombre, it) },
            placeholder = "Tu nombre",
            error = estado.errores[CampoRegistro.Nombre],
            habilitado = habilitado,
            opcionesTeclado = opcionesNombre,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(16.dp))
        CampoTexto(
            etiqueta = "Apellido",
            valor = datos.apellido,
            onValor = { onTexto(CampoRegistro.Apellido, it) },
            placeholder = "Tu apellido",
            error = estado.errores[CampoRegistro.Apellido],
            habilitado = habilitado,
            opcionesTeclado = opcionesNombre,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(16.dp))
        CampoTexto(
            etiqueta = "Correo electrónico",
            valor = datos.email,
            onValor = { onTexto(CampoRegistro.Email, it) },
            placeholder = "nombre@ejemplo.com",
            error = estado.errores[CampoRegistro.Email],
            habilitado = habilitado,
            opcionesTeclado = KeyboardOptions(
                keyboardType = KeyboardType.Email,
                imeAction = ImeAction.Next,
            ),
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(16.dp))
        val errorPassword = estado.errores[CampoRegistro.Password]
        CampoTexto(
            etiqueta = "Contraseña",
            valor = datos.password,
            onValor = { onTexto(CampoRegistro.Password, it) },
            placeholder = "Creá una contraseña",
            error = errorPassword,
            habilitado = habilitado,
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
            accionesTeclado = KeyboardActions(onDone = { foco.clearFocus() }),
            modifier = Modifier.fillMaxWidth(),
        )
        if (errorPassword == null) {
            Text(
                "Al menos $MIN_PASSWORD caracteres, que no sean solo números.",
                style = MaterialTheme.typography.bodySmall,
                color = EstuColores.Slate500,
                modifier = Modifier.fillMaxWidth().padding(top = 6.dp),
            )
        }
        Spacer(Modifier.height(12.dp))

        Casilla(
            texto = AnnotatedString("Declaro tener 18 años cumplidos"),
            marcada = datos.declaraMayor18,
            onCambio = { onCasilla(CampoRegistro.Mayor18, it) },
            error = estado.errores[CampoRegistro.Mayor18],
            habilitada = habilitado,
            modifier = Modifier.fillMaxWidth(),
        )
        CasillaTerminos(
            marcada = datos.aceptaTerminos,
            onCambio = { onCasilla(CampoRegistro.Terminos, it) },
            error = estado.errores[CampoRegistro.Terminos],
            habilitada = habilitado,
            modifier = Modifier.fillMaxWidth(),
        )

        Spacer(Modifier.height(20.dp))
        BotonPrincipal(
            texto = "Crear mi cuenta",
            onClick = enviar,
            habilitado = estado.puedeEnviar,
            cargando = estado.cargando,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(12.dp))
        Text(
            "Te vamos a mandar un correo para confirmar tu dirección antes de activar la cuenta.",
            style = MaterialTheme.typography.labelSmall,
            color = EstuColores.Slate500,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )

        google(habilitado)

        Spacer(Modifier.height(24.dp))
        TextoConEnlace(
            texto = "¿Ya tenés cuenta?",
            enlace = "Iniciá sesión",
            onEnlace = onIrALogin,
            habilitado = habilitado,
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

/**
 * "Acepto los Términos y Condiciones y la Política de privacidad", como
 * `parciales/casilla.html`. Los enlaces abren el texto en una ventana
 * dentro de la app, sin marcar la casilla: aceptar sigue siendo un paso
 * expreso de la persona.
 */
@Composable
internal fun CasillaTerminos(
    marcada: Boolean,
    onCambio: (Boolean) -> Unit,
    error: String?,
    habilitada: Boolean,
    modifier: Modifier = Modifier,
) {
    var legal by rememberSaveable { mutableStateOf<DocumentoLegal?>(null) }
    legal?.let { ModalLegal(it, onCerrar = { legal = null }) }
    val texto = remember { textoTerminos(onAbrir = { legal = it }) }
    Casilla(
        texto = texto,
        marcada = marcada,
        onCambio = onCambio,
        error = error,
        habilitada = habilitada,
        modifier = modifier,
    )
}

private fun textoTerminos(onAbrir: (DocumentoLegal) -> Unit): AnnotatedString {
    val estilo = TextLinkStyles(
        SpanStyle(
            color = EstuColores.Brand600,
            fontWeight = FontWeight.SemiBold,
            textDecoration = TextDecoration.Underline,
        ),
    )
    fun enlace(documento: DocumentoLegal) = LinkAnnotation.Clickable(
        tag = documento.name,
        styles = estilo,
        linkInteractionListener = { onAbrir(documento) },
    )
    return buildAnnotatedString {
        append("Acepto los ")
        withLink(enlace(DocumentoLegal.Terminos)) { append(DocumentoLegal.Terminos.titulo) }
        append(" y la ")
        withLink(enlace(DocumentoLegal.Privacidad)) { append(DocumentoLegal.Privacidad.titulo) }
    }
}

@Preview(showBackground = true, heightDp = 1200)
@Composable
private fun RegistroPreview() {
    EstuGuiaTheme {
        RegistroContenido(
            estado = RegistroUiState(
                datos = DatosRegistro(nombre = "Ana", email = "ana@ejemplo", declaraMayor18 = true),
                errores = mapOf(
                    CampoRegistro.Email to "Ingresá un correo electrónico válido.",
                    CampoRegistro.Terminos to "Tenés que aceptar los Términos y Condiciones.",
                ),
            ),
            onTexto = { _, _ -> },
            onCasilla = { _, _ -> },
            onCrearCuenta = {},
            onReenviar = {},
            onIrALogin = {},
            onExplorarSinCuenta = {},
        )
    }
}
