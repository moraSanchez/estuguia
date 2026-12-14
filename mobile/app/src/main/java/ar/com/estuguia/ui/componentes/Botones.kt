package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstuColores

/** Degradé del botón principal de la web: 135°, brand-600 → indigo-600. */
val DegradePrincipal = Brush.linearGradient(listOf(EstuColores.Brand600, EstuColores.Indigo600))

/**
 * Botón principal (`.btn-gradient-primary`): píldora con degradé, sombra
 * azul y flecha opcional. Deshabilitado queda al 40 %, como en la web.
 */
@Composable
fun BotonPrincipal(
    texto: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    habilitado: Boolean = true,
    cargando: Boolean = false,
    icono: ImageVector? = Icons.AutoMirrored.Outlined.ArrowForward,
) {
    val activo = habilitado && !cargando
    Button(
        onClick = onClick,
        enabled = activo,
        shape = CircleShape,
        colors = ButtonDefaults.buttonColors(
            containerColor = Color.Transparent,
            contentColor = Color.White,
            disabledContainerColor = Color.Transparent,
            disabledContentColor = Color.White,
        ),
        contentPadding = PaddingValues(horizontal = 20.dp, vertical = 12.dp),
        modifier = modifier
            .defaultMinSize(minHeight = 48.dp)
            .alpha(if (activo || cargando) 1f else 0.4f)
            .then(
                if (activo) {
                    Modifier.shadow(
                        elevation = 10.dp,
                        shape = CircleShape,
                        ambientColor = EstuColores.Brand600,
                        spotColor = EstuColores.Brand600,
                    )
                } else {
                    Modifier
                },
            )
            .background(DegradePrincipal, CircleShape),
    ) {
        Box(contentAlignment = Alignment.Center) {
            if (cargando) {
                CircularProgressIndicator(
                    modifier = Modifier.size(20.dp),
                    strokeWidth = 2.dp,
                    color = Color.White,
                )
            } else {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Text(texto, style = MaterialTheme.typography.labelLarge)
                    if (icono != null) {
                        Icon(icono, contentDescription = null, modifier = Modifier.size(16.dp))
                    }
                }
            }
        }
    }
}

/** Botón secundario: píldora blanca con borde suave (estilo «Ingresar» del nav). */
@Composable
fun BotonSecundario(
    texto: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    icono: ImageVector? = null,
    habilitado: Boolean = true,
) {
    OutlinedButton(
        onClick = onClick,
        enabled = habilitado,
        shape = CircleShape,
        border = BorderStroke(1.dp, EstuColores.Slate200),
        colors = ButtonDefaults.outlinedButtonColors(
            containerColor = Color.White,
            contentColor = EstuColores.Slate800,
        ),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
        modifier = modifier,
    ) {
        if (icono != null) {
            Icon(icono, contentDescription = null, modifier = Modifier.size(16.dp))
            Box(Modifier.size(8.dp))
        }
        Text(texto, style = MaterialTheme.typography.labelLarge)
    }
}
