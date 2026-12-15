package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstiloEtiquetaChica
import ar.com.estuguia.ui.theme.EstuColores

/** Tonos de las etiquetas y avisos de la web. */
enum class Tono(val fondo: Color, val borde: Color, val texto: Color) {
    Marca(EstuColores.Brand50, EstuColores.Brand100, EstuColores.Brand700),
    Acento(EstuColores.Indigo50, EstuColores.Indigo100, EstuColores.Indigo600),
    Neutro(EstuColores.Slate100, EstuColores.Slate200, EstuColores.Slate600),
    Error(EstuColores.Rose50, EstuColores.Rose200, EstuColores.Rose700),
    Pendiente(EstuColores.Amber50, EstuColores.Amber200, EstuColores.Amber800),
    Exito(EstuColores.Emerald50, EstuColores.Emerald200, EstuColores.Emerald700),
}

/** Etiqueta chica en mayúsculas (ej.: tipo de gestión en la tarjeta). */
@Composable
fun Etiqueta(texto: String, tono: Tono = Tono.Marca, modifier: Modifier = Modifier) {
    Surface(
        shape = MaterialTheme.shapes.extraSmall,
        color = tono.fondo,
        contentColor = tono.texto,
        modifier = modifier,
    ) {
        Text(
            texto.uppercase(),
            style = EstiloEtiquetaChica,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp),
        )
    }
}

/** Chip de filtro (`.chip`): píldora blanca; activa en índigo suave. */
@Composable
fun ChipFiltro(
    texto: String,
    activo: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        onClick = onClick,
        shape = CircleShape,
        color = if (activo) EstuColores.Indigo50 else Color.White,
        contentColor = if (activo) EstuColores.Indigo600 else EstuColores.Slate600,
        border = BorderStroke(1.dp, if (activo) EstuColores.Indigo100 else EstuColores.Slate200),
        modifier = modifier,
    ) {
        Text(
            texto,
            style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.SemiBold),
            modifier = Modifier.padding(horizontal = 15.dp, vertical = 7.dp),
        )
    }
}

/** Caja de aviso con ícono (errores, pendientes, confirmaciones). */
@Composable
fun CajaAviso(
    texto: String,
    tono: Tono,
    modifier: Modifier = Modifier,
    icono: ImageVector? = null,
) {
    Surface(
        shape = MaterialTheme.shapes.medium,
        color = tono.fondo,
        contentColor = tono.texto,
        border = BorderStroke(1.dp, tono.borde),
        modifier = modifier,
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.Top,
        ) {
            if (icono != null) {
                Icon(icono, contentDescription = null, modifier = Modifier.padding(top = 2.dp).size(16.dp))
            }
            Text(texto, style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.SemiBold))
        }
    }
}
