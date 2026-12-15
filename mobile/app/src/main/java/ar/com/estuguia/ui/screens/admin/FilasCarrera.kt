package ar.com.estuguia.ui.screens.admin

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Undo
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import ar.com.estuguia.data.model.Opcion
import ar.com.estuguia.data.model.OpcionId
import ar.com.estuguia.ui.componentes.CampoFecha
import ar.com.estuguia.ui.componentes.CampoSeleccion
import ar.com.estuguia.ui.componentes.CampoTexto
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstuColores

/** Las filas de «Dónde se dicta» o de «Inscripción», con el botón de agregar. */
@Composable
internal fun <T : Fila> ListaFilas(
    filas: List<T>,
    errores: ErroresLista,
    textoAgregar: String,
    habilitado: Boolean,
    onAgregar: () -> Unit,
    onEditar: (T) -> Unit,
    onQuitar: (T) -> Unit,
    titulo: (T) -> String,
    detalle: (T) -> String,
) {
    errores.general?.let { TextoError(it) }
    filas.forEach { fila ->
        TarjetaFila(
            fila = fila,
            titulo = titulo(fila),
            detalle = detalle(fila),
            error = errores.filas[fila.clave]?.let(::erroresConCampo),
            habilitado = habilitado,
            onEditar = { onEditar(fila) },
            onQuitar = { onQuitar(fila) },
        )
    }
    BotonPanel(
        texto = textoAgregar,
        icono = Icons.Outlined.Add,
        variante = VarianteAccion.Neutro,
        habilitado = habilitado,
        onClick = onAgregar,
    )
}

@Composable
private fun TarjetaFila(
    fila: Fila,
    titulo: String,
    detalle: String,
    error: String?,
    habilitado: Boolean,
    onEditar: () -> Unit,
    onQuitar: () -> Unit,
) {
    val forma = RoundedCornerShape(16.dp)
    val tachado = if (fila.quitar) TextDecoration.LineThrough else null
    Row(
        Modifier
            .fillMaxWidth()
            .clip(forma)
            .background(EstuColores.Slate50, forma)
            .border(1.dp, if (error != null) EstuColores.Rose600 else EstuColores.Slate200, forma)
            .clickable(
                enabled = habilitado && !fila.quitar,
                role = Role.Button,
                onClickLabel = "Editar",
                onClick = onEditar,
            )
            .padding(start = 16.dp, top = 12.dp, bottom = 12.dp, end = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(
                titulo,
                style = estilo(14, FontWeight.SemiBold).copy(textDecoration = tachado),
                color = if (fila.quitar) EstuColores.Slate500 else EstuColores.Slate800,
            )
            Text(
                detalle,
                style = estilo(13).copy(textDecoration = tachado),
                color = EstuColores.Slate500,
            )
            if (fila.quitar) {
                Text("Se quita al guardar", style = estilo(12, FontWeight.SemiBold), color = EstuColores.Rose600)
            }
            error?.let { TextoError(it) }
        }
        IconButton(onClick = onQuitar, enabled = habilitado) {
            if (fila.quitar) {
                Icon(
                    Icons.AutoMirrored.Outlined.Undo,
                    "No quitar $titulo",
                    tint = EstuColores.Brand600,
                    modifier = Modifier.size(20.dp),
                )
            } else {
                Icon(
                    Icons.Outlined.DeleteOutline,
                    "Quitar $titulo",
                    tint = EstuColores.Rose600,
                    modifier = Modifier.size(20.dp),
                )
            }
        }
    }
}

@Composable
internal fun HojaOferta(
    fila: FilaOferta,
    sedes: List<OpcionId>,
    modalidades: List<Opcion>,
    errores: Map<String, String>,
    onCambiar: (FilaOferta) -> Unit,
    onListo: () -> Unit,
    onCerrar: () -> Unit,
) {
    HojaFila(if (fila.esNueva) "Agregar sede" else "Editar sede", errorDeFila(errores, fila), onListo, onCerrar) {
        CampoSeleccion(
            etiqueta = "Sede",
            opciones = remember(sedes) {
                listOf<Pair<Int?, String>>(null to SIN_SEDE) + sedes.map { it.id to it.etiqueta }
            },
            elegida = fila.sede,
            onElegir = { onCambiar(fila.copy(sede = it)) },
            error = errores["sede"],
            buscador = sedes.size > SEDES_SIN_BUSCADOR,
            modifier = Modifier.fillMaxWidth(),
        )
        CampoSeleccion(
            etiqueta = "Modalidad",
            opciones = remember(modalidades) {
                listOf("" to SIN_MODALIDAD) + modalidades.map { it.valor to it.etiqueta }
            },
            elegida = fila.modalidad,
            onElegir = { onCambiar(fila.copy(modalidad = it)) },
            error = errores["modalidad"],
            modifier = Modifier.fillMaxWidth(),
        )
        CampoTexto(
            etiqueta = "Turnos",
            valor = fila.turnos,
            onValor = { onCambiar(fila.copy(turnos = it)) },
            placeholder = "Ej.: Mañana, Noche",
            error = errores["turnos"],
            opcionesTeclado = KeyboardOptions(
                capitalization = KeyboardCapitalization.Sentences,
                imeAction = ImeAction.Done,
            ),
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

private const val SEDES_SIN_BUSCADOR = 8

@Composable
internal fun HojaPeriodo(
    fila: FilaPeriodo,
    errores: Map<String, String>,
    onCambiar: (FilaPeriodo) -> Unit,
    onListo: () -> Unit,
    onCerrar: () -> Unit,
) {
    HojaFila(
        if (fila.esNueva) "Agregar período" else "Editar período", errorDeFila(errores, fila), onListo, onCerrar,
    ) {
        CampoTexto(
            etiqueta = "Ciclo lectivo",
            valor = fila.ciclo,
            onValor = { onCambiar(fila.copy(ciclo = it)) },
            placeholder = "Ej.: 2027",
            error = errores["ciclo_lectivo"],
            opcionesTeclado = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Done),
            modifier = Modifier.fillMaxWidth(),
        )
        CampoFecha(
            etiqueta = "Fecha inicio",
            fecha = fila.inicio,
            onFecha = { onCambiar(fila.copy(inicio = it)) },
            error = errores["fecha_inicio"],
            modifier = Modifier.fillMaxWidth(),
        )
        CampoFecha(
            etiqueta = "Fecha fin",
            fecha = fila.fin,
            onFecha = { onCambiar(fila.copy(fin = it)) },
            error = errores["fecha_fin"],
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

/** Hoja inferior: «Listo» pasa los datos al formulario; se guardan con la carrera. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun HojaFila(
    titulo: String,
    error: String?,
    onListo: () -> Unit,
    onCerrar: () -> Unit,
    nota: String = "Se guarda con los botones de la carrera.",
    campos: @Composable ColumnScope.() -> Unit,
) {
    ModalBottomSheet(
        onDismissRequest = onCerrar,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = Color.White,
        scrimColor = EstuColores.Slate900.copy(alpha = 0.45f),
        dragHandle = null,
    ) {
        Column(
            Modifier.verticalScroll(rememberScrollState()).navigationBarsPadding().padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    titulo,
                    style = estiloDisplay(18, FontWeight.Bold),
                    color = EstuColores.Slate900,
                    modifier = Modifier.weight(1f),
                )
                IconButton(
                    onClick = onCerrar,
                    modifier = Modifier.size(32.dp).background(EstuColores.Slate100, CircleShape),
                ) {
                    Icon(
                        Icons.Outlined.Close,
                        contentDescription = "Cerrar",
                        tint = EstuColores.Slate600,
                        modifier = Modifier.size(16.dp),
                    )
                }
            }
            campos()
            error?.let { TextoError(it) }
            Row(
                Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text(
                    nota,
                    style = estilo(12),
                    color = EstuColores.Slate500,
                    modifier = Modifier.weight(1f),
                )
                BotonPanel("Listo", VarianteAccion.Ok, onListo, icono = Icons.Outlined.Check)
            }
        }
    }
}

@Composable
private fun TextoError(texto: String) =
    Text(texto, style = estilo(12, FontWeight.SemiBold), color = EstuColores.Rose600)
