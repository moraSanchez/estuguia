package ar.com.estuguia.ui.screens.acceso

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.MarkEmailUnread
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.ui.text.TextLinkStyles
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withLink
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.R
import ar.com.estuguia.data.google.IngresoGoogle
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.TarjetaEstuGuia
import ar.com.estuguia.ui.componentes.fondoCielo
import ar.com.estuguia.ui.theme.EstiloEtiquetaChica
import ar.com.estuguia.ui.theme.EstuColores
import kotlinx.coroutines.launch

/** Estilo de los enlaces de texto de las pantallas de acceso (brand-600, semibold). */
private val estiloEnlace = TextLinkStyles(SpanStyle(color = EstuColores.Brand600, fontWeight = FontWeight.SemiBold))

/** Texto chico con un enlace al final, como el pie de `ingresar.html`. */
@Composable
fun TextoConEnlace(
    texto: String,
    enlace: String,
    onEnlace: () -> Unit,
    modifier: Modifier = Modifier,
    habilitado: Boolean = true,
) {
    val anotado = remember(texto, enlace, habilitado, onEnlace) {
        buildAnnotatedString {
            if (texto.isNotEmpty()) append("$texto ")
            if (habilitado) {
                withLink(LinkAnnotation.Clickable(enlace, estiloEnlace) { onEnlace() }) { append(enlace) }
            } else {
                withStyle(SpanStyle(color = EstuColores.Brand600, fontWeight = FontWeight.SemiBold)) { append(enlace) }
            }
        }
    }
    Text(
        anotado,
        style = MaterialTheme.typography.bodySmall,
        color = EstuColores.Slate500,
        textAlign = TextAlign.Center,
        modifier = modifier,
    )
}

/**
 * Caja ámbar de `ingresar.html` para una cuenta que todavía no activó el
 * correo, con «Reenviar el correo de activación».
 */
@Composable
fun CajaCuentaPendiente(
    email: String,
    enRegistro: Boolean,
    reenviando: Boolean,
    onReenviar: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        shape = MaterialTheme.shapes.large,
        color = EstuColores.Amber50,
        contentColor = EstuColores.Amber900,
        border = BorderStroke(1.dp, EstuColores.Amber200),
        modifier = modifier,
    ) {
        Column(Modifier.padding(16.dp)) {
            Row(verticalAlignment = Alignment.Top) {
                Icon(
                    Icons.Outlined.MarkEmailUnread,
                    contentDescription = null,
                    modifier = Modifier.padding(top = 2.dp).size(16.dp),
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    tituloCuentaPendiente(enRegistro),
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold,
                )
            }
            Spacer(Modifier.height(4.dp))
            Text(
                buildAnnotatedString {
                    append("Abrí el enlace que te mandamos a ")
                    withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append(email) }
                    append(". Si no lo encontrás (revisá spam), pedí uno nuevo.")
                },
                style = MaterialTheme.typography.bodySmall,
                color = EstuColores.Amber800,
            )
            Spacer(Modifier.height(12.dp))
            OutlinedButton(
                onClick = onReenviar,
                enabled = !reenviando,
                shape = CircleShape,
                border = BorderStroke(1.dp, EstuColores.Amber200),
                colors = ButtonDefaults.outlinedButtonColors(
                    containerColor = Color.White,
                    contentColor = EstuColores.Amber900,
                ),
                modifier = Modifier.fillMaxWidth(),
            ) {
                if (reenviando) {
                    CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp, color = EstuColores.Amber900)
                } else {
                    Icon(Icons.AutoMirrored.Outlined.Send, contentDescription = null, modifier = Modifier.size(16.dp))
                }
                Spacer(Modifier.width(8.dp))
                Text("Reenviar el correo de activación", style = MaterialTheme.typography.labelLarge)
            }
        }
    }
}

/**
 * «o continuá con Google» y el botón, como `ingresar.html`. Si falta el
 * client ID (`estuguia.googleClientId`) no se muestra nada, igual que la
 * web sin `google_client_id`. Una cuenta nueva sigue en «Un paso más».
 */
@Composable
fun SeccionGoogle(
    enRegistro: Boolean,
    habilitado: Boolean,
    onUnPasoMas: () -> Unit,
    viewModel: GoogleViewModel = viewModel(factory = GoogleViewModel.Factory),
) {
    if (!IngresoGoogle.disponible) return
    val cargando by viewModel.cargando.collectAsStateWithLifecycle()
    val contexto = LocalContext.current
    val scope = rememberCoroutineScope()
    val mensajero = LocalMensajero.current

    LaunchedEffect(viewModel) {
        viewModel.eventos.collect { evento ->
            when (evento) {
                is EventoGoogle.Mensaje -> mensajero.mostrar(evento.texto, evento.tipo)
                EventoGoogle.UnPasoMas -> onUnPasoMas()
            }
        }
    }

    Row(
        modifier = Modifier.fillMaxWidth().padding(vertical = 24.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        HorizontalDivider(Modifier.weight(1f), color = EstuColores.Slate200)
        Text(
            "O CONTINUÁ CON GOOGLE",
            style = EstiloEtiquetaChica,
            color = EstuColores.Slate400,
            modifier = Modifier.padding(horizontal = 12.dp),
        )
        HorizontalDivider(Modifier.weight(1f), color = EstuColores.Slate200)
    }
    BotonGoogle(
        cargando = cargando,
        habilitado = habilitado,
        onClick = {
            scope.launch { viewModel.usar(IngresoGoogle.elegirCuenta(contexto)) }
        },
    )
    if (enRegistro) {
        Spacer(Modifier.height(8.dp))
        Text(
            "Si es tu primera vez, te vamos a pedir que confirmes que sos mayor de 18 años y aceptes los Términos.",
            style = MaterialTheme.typography.labelSmall,
            color = EstuColores.Slate500,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

/** `.boton-google` de la web: blanco, borde #dadce0, logo de 4 colores. */
@Composable
private fun BotonGoogle(cargando: Boolean, habilitado: Boolean, onClick: () -> Unit) {
    OutlinedButton(
        onClick = onClick,
        enabled = habilitado && !cargando,
        shape = CircleShape,
        border = BorderStroke(1.dp, Color(0xFFDADCE0)),
        colors = ButtonDefaults.outlinedButtonColors(
            containerColor = Color.White,
            contentColor = Color(0xFF1F1F1F),
            disabledContainerColor = Color.White,
        ),
        modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
    ) {
        Row(horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
            if (cargando) {
                CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp, color = EstuColores.Brand600)
            } else {
                Image(painterResource(R.drawable.logo_google), contentDescription = null, modifier = Modifier.size(20.dp))
            }
            Spacer(Modifier.width(12.dp))
            Text("Continuar con Google", fontSize = 15.sp, fontWeight = FontWeight.Medium)
        }
    }
}

/**
 * Tarjeta centrada sobre el fondo «cielo», como `cuenta/base_tarjeta.html`
 * (activación, recuperar contraseña y «Un paso más» de Google).
 */
@Composable
fun TarjetaAcceso(
    modifier: Modifier = Modifier,
    alineacion: Alignment.Horizontal = Alignment.Start,
    contenido: @Composable ColumnScope.() -> Unit,
) {
    Box(modifier.fillMaxSize().background(Color.White)) {
        Box(Modifier.fillMaxWidth().height(320.dp).alpha(0.7f).fondoCielo())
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
                Column(Modifier.padding(24.dp), horizontalAlignment = alineacion, content = contenido)
            }
        }
    }
}
