package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstuColores

/**
 * Casilla de verificación como `parciales/casilla.html`. Toda la fila es
 * tocable; si el texto trae un enlace, el enlace se abre sin marcarla.
 */
@Composable
fun Casilla(
    texto: AnnotatedString,
    marcada: Boolean,
    onCambio: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    error: String? = null,
    habilitada: Boolean = true,
) {
    Column(modifier) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(MaterialTheme.shapes.small)
                .toggleable(
                    value = marcada,
                    enabled = habilitada,
                    role = Role.Checkbox,
                    onValueChange = onCambio,
                )
                .padding(vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Checkbox(
                checked = marcada,
                onCheckedChange = null, // lo maneja la fila
                enabled = habilitada,
                colors = CheckboxDefaults.colors(
                    checkedColor = EstuColores.Brand600,
                    uncheckedColor = if (error != null) EstuColores.Rose500 else EstuColores.Slate300,
                ),
            )
            Spacer(Modifier.width(10.dp))
            Text(texto, style = MaterialTheme.typography.bodyMedium, color = EstuColores.Slate700)
        }
        if (error != null) {
            Text(
                error,
                style = MaterialTheme.typography.bodySmall,
                color = EstuColores.Rose600,
                modifier = Modifier.padding(start = 34.dp),
            )
        }
    }
}
