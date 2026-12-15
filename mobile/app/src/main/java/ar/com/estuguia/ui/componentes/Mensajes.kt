package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.Icon
import androidx.compose.material3.SnackbarData
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarVisuals
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

/** Tipos de los mensajes de Django (`messages.success`, `error`, `warning`). */
enum class TipoMensaje { Exito, Error, Aviso }

private data class VisualMensaje(
    override val message: String,
    val tipo: TipoMensaje,
) : SnackbarVisuals {
    override val actionLabel: String? = null
    override val withDismissAction: Boolean = false
    override val duration: SnackbarDuration = SnackbarDuration.Long
}

/**
 * Muestra los mensajes de confirmación o error que la web muestra después
 * de una acción (guardar una carrera, pedir información…).
 */
class Mensajero(val estado: SnackbarHostState, private val scope: CoroutineScope) {

    fun mostrar(texto: String, tipo: TipoMensaje = TipoMensaje.Exito) {
        scope.launch {
            estado.currentSnackbarData?.dismiss()
            estado.showSnackbar(VisualMensaje(texto, tipo))
        }
    }
}

/** El [Mensajero] de la app; lo provee la navegación principal. */
val LocalMensajero = staticCompositionLocalOf<Mensajero> {
    error("Falta proveer LocalMensajero")
}

/**
 * Aviso oscuro de `parciales/mensajes.html`: fondo slate-900, texto
 * blanco y el ícono del tipo (check emerald, alerta rose o amber).
 */
@Composable
fun AvisoMensaje(datos: SnackbarData) {
    val tipo = (datos.visuals as? VisualMensaje)?.tipo ?: TipoMensaje.Exito
    val (icono, color) = when (tipo) {
        TipoMensaje.Exito -> Icons.Outlined.CheckCircle to Color(0xFF34D399)
        TipoMensaje.Error -> Icons.Outlined.ErrorOutline to Color(0xFFFB7185)
        TipoMensaje.Aviso -> Icons.Outlined.WarningAmber to Color(0xFFFBBF24)
    }
    Row(
        modifier = Modifier
            .padding(horizontal = 20.dp, vertical = 8.dp)
            .fillMaxWidth()
            .shadow(12.dp, FormaCaja)
            .background(EstuColores.Slate900, FormaCaja)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Icon(icono, contentDescription = null, tint = color, modifier = Modifier.size(16.dp))
        Text(
            datos.visuals.message,
            style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.Medium, fontSize = 13.sp, lineHeight = 18.sp),
            color = Color.White,
        )
    }
}
