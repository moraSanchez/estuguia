package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.DoneAll
import androidx.compose.material.icons.outlined.Forum
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import ar.com.estuguia.data.model.EstadoLead
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter

/** Colores de la insignia de estado (`parciales/estado_consulta.html`). */
enum class TonoEstado(val fondo: Color, val texto: Color) {
    Conversacion(EstuColores.Emerald50, EstuColores.Emerald700),
    Visto(EstuColores.Indigo50, EstuColores.Indigo600),
    Enviado(EstuColores.Brand50, EstuColores.Brand700),
    Pendiente(EstuColores.Amber50, EstuColores.Amber700),
    Error(EstuColores.Rose50, EstuColores.Rose700),
    Apagado(EstuColores.Slate100, EstuColores.Slate500),
}

fun tonoEstado(estado: String): TonoEstado = when (estado) {
    EstadoLead.EN_CONVERSACION -> TonoEstado.Conversacion
    EstadoLead.VISTO -> TonoEstado.Visto
    EstadoLead.ENVIADO -> TonoEstado.Enviado
    EstadoLead.PENDIENTE -> TonoEstado.Pendiente
    EstadoLead.ERROR_ENVIO -> TonoEstado.Error
    else -> TonoEstado.Apagado
}

/** Ícono de cada estado: messages-square, eye, send, lock, check-check o clock. */
fun iconoEstado(estado: String): ImageVector = when (estado) {
    EstadoLead.EN_CONVERSACION -> Icons.Outlined.Forum
    EstadoLead.VISTO -> Icons.Outlined.Visibility
    EstadoLead.ENVIADO -> Icons.AutoMirrored.Outlined.Send
    EstadoLead.REVOCADO -> Icons.Outlined.Lock
    EstadoLead.CERRADO -> Icons.Outlined.DoneAll
    else -> Icons.Outlined.Schedule
}

/** Insignia del estado de una consulta: píldora 10px, negrita, mayúsculas. */
@Composable
fun EstadoConsulta(estado: String, nombre: String, modifier: Modifier = Modifier) {
    val tono = tonoEstado(estado)
    Row(
        modifier = modifier
            .background(tono.fondo, CircleShape)
            .padding(horizontal = 8.dp, vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Icon(iconoEstado(estado), contentDescription = null, tint = tono.texto, modifier = Modifier.size(12.dp))
        Text(
            nombre.uppercase(),
            style = TextStyle(
                fontFamily = Inter,
                fontWeight = FontWeight.Bold,
                fontSize = 10.sp,
                lineHeight = 14.sp,
                letterSpacing = 0.25.sp,
            ),
            color = tono.texto,
            maxLines = 1,
        )
    }
}

/** Color del estado en las solicitudes de «Mis favoritos». */
fun colorEstadoSolicitud(estado: String): Color = when (estado) {
    EstadoLead.REVOCADO, EstadoLead.CERRADO -> EstuColores.Slate500
    EstadoLead.ERROR_ENVIO -> EstuColores.Rose600
    else -> EstuColores.Emerald700
}

/** El `window.confirm()` de la web: el texto y Cancelar / Aceptar. */
@Composable
fun DialogoConfirmar(texto: String, onAceptar: () -> Unit, onCancelar: () -> Unit) {
    AlertDialog(
        onDismissRequest = onCancelar,
        containerColor = Color.White,
        text = {
            Text(
                texto,
                style = TextStyle(fontFamily = Inter, fontSize = 15.sp, lineHeight = 22.sp),
                color = EstuColores.Slate800,
            )
        },
        confirmButton = {
            TextButton(onClick = onAceptar) {
                Text("Aceptar", style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.SemiBold), color = EstuColores.Brand600)
            }
        },
        dismissButton = {
            TextButton(onClick = onCancelar) {
                Text("Cancelar", style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.SemiBold), color = EstuColores.Slate600)
            }
        },
    )
}
