package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.theme.EstuColores

/** El `<select>` redondeado de la web (orden y relación de la respuesta). */
@Composable
fun SelectorPildora(
    opciones: List<Pair<String, String>>,
    elegida: String,
    descripcion: String,
    onElegir: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    var abierto by remember { mutableStateOf(false) }
    val texto = opciones.firstOrNull { it.first == elegida }?.second ?: opciones.firstOrNull()?.second.orEmpty()
    Box(modifier) {
        Row(
            Modifier
                .clip(CircleShape)
                .background(Color.White, CircleShape)
                .border(1.dp, EstuColores.Slate200, CircleShape)
                .clickable(role = Role.DropdownList) { abierto = true }
                .semantics { contentDescription = "$descripcion: $texto" }
                .padding(start = 12.dp, end = 8.dp, top = 6.dp, bottom = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            Text(texto, style = estilo(13), color = EstuColores.Slate700, maxLines = 1)
            Icon(Icons.Outlined.ExpandMore, null, tint = EstuColores.Slate500, modifier = Modifier.size(16.dp))
        }
        DropdownMenu(expanded = abierto, onDismissRequest = { abierto = false }, containerColor = Color.White) {
            opciones.forEach { (valor, nombre) ->
                DropdownMenuItem(
                    text = {
                        Text(
                            nombre,
                            style = estilo(14, if (valor == elegida) FontWeight.SemiBold else FontWeight.Normal),
                            color = if (valor == elegida) EstuColores.Brand600 else EstuColores.Slate800,
                        )
                    },
                    onClick = {
                        abierto = false
                        if (valor != elegida) onElegir(valor)
                    },
                )
            }
        }
    }
}
