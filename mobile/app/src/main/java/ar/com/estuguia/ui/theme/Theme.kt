package ar.com.estuguia.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

/**
 * Esquinas de la web: `rounded-xl` (12) en campos y botones chicos,
 * `rounded-2xl` (16) en bloques y tarjetas de carrera, `rounded-3xl` (24)
 * en tarjetas grandes.
 */
val EstuFormas = Shapes(
    extraSmall = RoundedCornerShape(6.dp),
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(24.dp),
    extraLarge = RoundedCornerShape(28.dp),
)

private val Colores = with(EstuColores) {
    lightColorScheme(
        primary = Brand600,
        onPrimary = Color.White,
        primaryContainer = Brand50,
        onPrimaryContainer = Brand700,
        inversePrimary = Brand200,
        secondary = Indigo600,
        onSecondary = Color.White,
        secondaryContainer = Indigo50,
        onSecondaryContainer = Indigo600,
        tertiary = Amber700,
        onTertiary = Color.White,
        tertiaryContainer = Amber50,
        onTertiaryContainer = Amber900,
        error = Rose600,
        onError = Color.White,
        errorContainer = Rose50,
        onErrorContainer = Rose700,
        background = Color.White,
        onBackground = Slate900,
        surface = Color.White,
        onSurface = Slate900,
        surfaceVariant = Slate100,
        onSurfaceVariant = Slate500,
        surfaceContainerLowest = Color.White,
        surfaceContainerLow = Slate50,
        surfaceContainer = Slate50,
        surfaceContainerHigh = Slate100,
        surfaceContainerHighest = Slate100,
        outline = Slate200,
        outlineVariant = Slate100,
    )
}

/**
 * Tema de EstuGuía. La web no tiene modo oscuro, así que la app usa
 * siempre la paleta clara (decisión del Bloque 1; se puede revisar).
 */
@Composable
fun EstuGuiaTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = Colores,
        typography = EstuTipografia,
        shapes = EstuFormas,
        content = content,
    )
}
