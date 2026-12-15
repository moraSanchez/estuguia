package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstiloEtiquetaCampo
import ar.com.estuguia.ui.theme.EstuColores

/** Colores de los campos de la web: slate-50 → blanco al enfocar, borde brand-500. */
@Composable
fun coloresCampo() = OutlinedTextFieldDefaults.colors(
    focusedContainerColor = Color.White,
    unfocusedContainerColor = EstuColores.Slate50,
    disabledContainerColor = EstuColores.Slate50,
    errorContainerColor = Color.White,
    focusedBorderColor = EstuColores.Brand500,
    unfocusedBorderColor = EstuColores.Slate200,
    disabledBorderColor = EstuColores.Slate200,
    errorBorderColor = EstuColores.Rose600,
    focusedTextColor = EstuColores.Slate800,
    unfocusedTextColor = EstuColores.Slate800,
    focusedPlaceholderColor = EstuColores.Slate400,
    unfocusedPlaceholderColor = EstuColores.Slate400,
    focusedLeadingIconColor = EstuColores.Brand500,
    unfocusedLeadingIconColor = EstuColores.Slate400,
    focusedTrailingIconColor = EstuColores.Slate500,
    unfocusedTrailingIconColor = EstuColores.Slate400,
    cursorColor = EstuColores.Brand600,
)

/**
 * Campo de formulario como `parciales/campo.html`: etiqueta en mayúsculas
 * arriba, campo redondeado y error en rose debajo.
 */
@Composable
fun CampoTexto(
    etiqueta: String,
    valor: String,
    onValor: (String) -> Unit,
    modifier: Modifier = Modifier,
    placeholder: String? = null,
    error: String? = null,
    habilitado: Boolean = true,
    iconoInicio: (@Composable () -> Unit)? = null,
    iconoFin: (@Composable () -> Unit)? = null,
    transformacion: VisualTransformation = VisualTransformation.None,
    opcionesTeclado: KeyboardOptions = KeyboardOptions.Default,
    accionesTeclado: KeyboardActions = KeyboardActions.Default,
    /** Más de una: un `<textarea>` con ese alto mínimo. */
    lineas: Int = 1,
    /** A la derecha de la etiqueta (ej.: «¿Olvidaste tu contraseña?»). */
    accionEtiqueta: (@Composable () -> Unit)? = null,
) {
    Column(modifier) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                etiqueta.uppercase(),
                style = EstiloEtiquetaCampo,
                color = EstuColores.Slate500,
            )
            accionEtiqueta?.invoke()
        }
        Spacer(Modifier.height(6.dp))
        OutlinedTextField(
            value = valor,
            onValueChange = onValor,
            placeholder = placeholder?.let { { Text(it, style = MaterialTheme.typography.bodyMedium) } },
            leadingIcon = iconoInicio,
            trailingIcon = iconoFin,
            isError = error != null,
            enabled = habilitado,
            singleLine = lineas == 1,
            minLines = lineas,
            visualTransformation = transformacion,
            keyboardOptions = opcionesTeclado,
            keyboardActions = accionesTeclado,
            textStyle = MaterialTheme.typography.bodyMedium,
            shape = MaterialTheme.shapes.small,
            colors = coloresCampo(),
            modifier = Modifier.fillMaxWidth(),
        )
        if (error != null) {
            Spacer(Modifier.height(4.dp))
            Text(
                error,
                style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.SemiBold),
                color = EstuColores.Rose600,
            )
        }
    }
}
