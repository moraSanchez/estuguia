package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CalendarToday
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import ar.com.estuguia.ui.formato.fechaDosDigitos
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstiloEtiquetaCampo
import ar.com.estuguia.ui.theme.EstuColores
import java.text.Normalizer
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

private val ACENTOS = Regex("\\p{Mn}+")
private val ESPACIOS = Regex("\\s+")

private fun simplificar(texto: String): String =
    Normalizer.normalize(texto.lowercase(), Normalizer.Form.NFD).replace(ACENTOS, "")

/** Las opciones que contienen todas las palabras, sin importar acentos ni mayúsculas. */
fun <T> filtrarOpciones(opciones: List<Pair<T, String>>, filtro: String): List<Pair<T, String>> {
    val palabras = simplificar(filtro).split(ESPACIOS).filter { it.isNotEmpty() }
    if (palabras.isEmpty()) return opciones
    return opciones.filter { (_, texto) -> simplificar(texto).let { limpio -> palabras.all { it in limpio } } }
}

/**
 * Un `<select>` de formulario (`parciales/campo.html`): la lista se abre en
 * un diálogo. Con [buscador] suma un campo para filtrarla, para listas largas.
 */
@Composable
fun <T> CampoSeleccion(
    etiqueta: String,
    opciones: List<Pair<T, String>>,
    elegida: T,
    onElegir: (T) -> Unit,
    modifier: Modifier = Modifier,
    error: String? = null,
    habilitado: Boolean = true,
    buscador: Boolean = false,
) {
    var abierto by rememberSaveable { mutableStateOf(false) }
    val texto = opciones.firstOrNull { it.first == elegida }?.second.orEmpty()
    CajaCampo(etiqueta, texto, Icons.Outlined.ExpandMore, error, habilitado, modifier) { abierto = true }
    if (!abierto) return
    var filtro by rememberSaveable { mutableStateOf("") }
    val visibles = remember(opciones, filtro) { filtrarOpciones(opciones, filtro) }
    Dialog(onDismissRequest = { abierto = false }) {
        Column(
            Modifier
                .fillMaxWidth()
                .heightIn(max = 560.dp)
                .background(Color.White, FormaTarjeta)
                .padding(16.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    etiqueta,
                    style = estiloDisplay(18, FontWeight.Bold),
                    color = EstuColores.Slate900,
                    modifier = Modifier.weight(1f),
                )
                IconButton(onClick = { abierto = false }) {
                    Icon(Icons.Outlined.Close, "Cerrar", tint = EstuColores.Slate600, modifier = Modifier.size(18.dp))
                }
            }
            if (buscador) {
                OutlinedTextField(
                    value = filtro,
                    onValueChange = { filtro = it },
                    placeholder = { Text("Buscar…", style = estilo(14), color = EstuColores.Slate400) },
                    leadingIcon = { Icon(Icons.Outlined.Search, null, modifier = Modifier.size(16.dp)) },
                    singleLine = true,
                    textStyle = estilo(14),
                    shape = CircleShape,
                    colors = coloresCampo(),
                    modifier = Modifier.fillMaxWidth().padding(bottom = 8.dp),
                )
            }
            if (visibles.isEmpty()) {
                Text(
                    "No encontramos opciones con ese texto.",
                    style = estilo(14),
                    color = EstuColores.Slate500,
                    modifier = Modifier.padding(vertical = 16.dp),
                )
            }
            LazyColumn(Modifier.fillMaxWidth()) {
                items(visibles) { (valor, nombre) ->
                    val actual = valor == elegida
                    Text(
                        nombre,
                        style = estilo(14, if (actual) FontWeight.SemiBold else FontWeight.Normal),
                        color = if (actual) EstuColores.Brand600 else EstuColores.Slate800,
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(10.dp))
                            .clickable(role = Role.Button) {
                                abierto = false
                                onElegir(valor)
                            }
                            .padding(12.dp),
                    )
                }
            }
        }
    }
}

/** Un `<input type="date">`: [fecha] es `AAAA-MM-DD`, o vacía. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CampoFecha(
    etiqueta: String,
    fecha: String,
    onFecha: (String) -> Unit,
    modifier: Modifier = Modifier,
    error: String? = null,
    habilitado: Boolean = true,
) {
    var abierto by rememberSaveable { mutableStateOf(false) }
    val texto = if (fecha.isEmpty()) "Elegí la fecha" else fechaDosDigitos(fecha)
    CajaCampo(etiqueta, texto, Icons.Outlined.CalendarToday, error, habilitado, modifier) { abierto = true }
    if (!abierto) return
    // El calendario de Material trabaja en UTC: así no se corre un día.
    val estado = rememberDatePickerState(
        initialSelectedDateMillis = runCatching { LocalDate.parse(fecha) }.getOrNull()
            ?.atStartOfDay(ZoneOffset.UTC)?.toInstant()?.toEpochMilli(),
    )
    DatePickerDialog(
        onDismissRequest = { abierto = false },
        confirmButton = {
            TextButton(
                enabled = estado.selectedDateMillis != null,
                onClick = {
                    abierto = false
                    estado.selectedDateMillis?.let {
                        onFecha(Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate().toString())
                    }
                },
            ) { Text("Aceptar") }
        },
        dismissButton = { TextButton(onClick = { abierto = false }) { Text("Cancelar") } },
    ) {
        DatePicker(estado)
    }
}

/** Etiqueta, caja tocable y error, con el mismo aspecto que [CampoTexto]. */
@Composable
private fun CajaCampo(
    etiqueta: String,
    texto: String,
    icono: ImageVector,
    error: String?,
    habilitado: Boolean,
    modifier: Modifier,
    onClick: () -> Unit,
) {
    val forma = MaterialTheme.shapes.small
    Column(modifier, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(etiqueta.uppercase(), style = EstiloEtiquetaCampo, color = EstuColores.Slate500)
        Row(
            Modifier
                .fillMaxWidth()
                .clip(forma)
                .background(EstuColores.Slate50, forma)
                .border(1.dp, if (error != null) EstuColores.Rose600 else EstuColores.Slate200, forma)
                .clickable(enabled = habilitado, role = Role.DropdownList, onClick = onClick)
                .semantics { contentDescription = "$etiqueta: $texto" }
                .heightIn(min = 52.dp)
                .padding(horizontal = 16.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                texto,
                style = MaterialTheme.typography.bodyMedium,
                color = EstuColores.Slate800,
                modifier = Modifier.weight(1f),
            )
            Icon(icono, null, tint = EstuColores.Slate500, modifier = Modifier.size(18.dp))
        }
        if (error != null) {
            Text(
                error,
                style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.SemiBold),
                color = EstuColores.Rose600,
            )
        }
    }
}
