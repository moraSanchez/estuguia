package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstuColores

/**
 * Tarjeta blanca de la web: borde gris claro y sombra suave. Con
 * `grande = true` usa `rounded-3xl` y la sombra amplia de las fichas.
 */
@Composable
fun TarjetaEstuGuia(
    modifier: Modifier = Modifier,
    grande: Boolean = false,
    contenido: @Composable ColumnScope.() -> Unit,
) {
    val forma: Shape = if (grande) MaterialTheme.shapes.large else MaterialTheme.shapes.medium
    val sombra: Dp = if (grande) 16.dp else 2.dp
    Card(
        shape = forma,
        colors = CardDefaults.cardColors(containerColor = Color.White),
        border = BorderStroke(1.dp, if (grande) Color.White else EstuColores.Slate200),
        modifier = modifier.shadow(
            elevation = sombra,
            shape = forma,
            ambientColor = EstuColores.Indigo600.copy(alpha = 0.10f),
            spotColor = EstuColores.Indigo600.copy(alpha = 0.10f),
        ),
        content = contenido,
    )
}

/**
 * Pestañas segmentadas del login (fondo slate-100, la elegida en blanco).
 * Cada opción recibe `null` como acción si no está disponible.
 */
@Composable
fun PestanasSegmentadas(
    opciones: List<Pair<String, (() -> Unit)?>>,
    elegida: Int,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .background(EstuColores.Slate100, CircleShape)
            .padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        opciones.forEachIndexed { indice, (texto, accion) ->
            val esElegida = indice == elegida
            val forma = CircleShape
            Box(
                modifier = Modifier
                    .weight(1f)
                    .then(if (esElegida) Modifier.shadow(1.dp, forma) else Modifier)
                    .background(if (esElegida) Color.White else Color.Transparent, forma)
                    .clip(forma)
                    .then(if (accion != null && !esElegida) Modifier.clickable(onClick = accion) else Modifier)
                    .padding(vertical = 8.dp),
            ) {
                Text(
                    texto,
                    style = MaterialTheme.typography.labelLarge,
                    color = if (esElegida) EstuColores.Slate900 else EstuColores.Slate500,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}
