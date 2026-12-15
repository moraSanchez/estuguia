package ar.com.estuguia.ui.screens.admin

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.LeadPanel
import ar.com.estuguia.data.model.LeadsPanel
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ChipFiltro
import ar.com.estuguia.ui.componentes.DialogoConfirmar
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.EstadoConsulta
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.SelectorPildora
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.componentes.coloresCampo
import ar.com.estuguia.ui.formato.fechaHoraDosDigitos
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.theme.EstuColores
import kotlinx.coroutines.launch

/** Posición de los filtros en la lista: encabezado, filtros. */
private const val INDICE_FILTROS_LEADS = 1

/**
 * Solicitudes de información (leads), como la lista del Django Admin: solo
 * lectura, con búsqueda, estados y reenvío de las que no salieron.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LeadsScreen(
    onSeccion: (SeccionPanel) -> Unit,
    onDetalle: (Int) -> Unit,
    viewModel: LeadsViewModel = viewModel(factory = LeadsViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val mensajero = LocalMensajero.current
    val lista = rememberLazyListState()
    val scope = rememberCoroutineScope()

    LaunchedEffect(viewModel) {
        viewModel.avisos.collect { mensajero.mostrar(it.texto, it.tipo) }
    }
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }

    val datos = estado.datos
    val sinPermiso = estado.sinPermiso
    when {
        datos != null -> PullToRefreshBox(
            isRefreshing = estado.actualizando,
            onRefresh = viewModel::actualizar,
            modifier = Modifier.fillMaxSize().background(EstuColores.Slate50).imePadding(),
        ) {
            LazyColumn(
                state = lista,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 32.dp, bottom = 40.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                // Si cambia el orden, actualizar INDICE_FILTROS_LEADS.
                item(key = "encabezado") { Encabezado(onSeccion) }
                item(key = "filtros") { Filtros(datos, estado, viewModel) }
                item(key = "seleccion") { Seleccion(datos, estado, viewModel) }
                if (datos.leads.isEmpty()) {
                    item(key = "sin-solicitudes") {
                        TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true) {
                            TextoVacio("No hay solicitudes con estos filtros.")
                        }
                    }
                }
                items(datos.leads, key = { "lead-${it.id}" }) { lead ->
                    TarjetaLead(
                        lead = lead,
                        estado = estado,
                        onMarcar = { viewModel.marcar(lead.id, it) },
                        onDetalle = { onDetalle(lead.id) },
                    )
                }
                if (datos.paginas > 1) {
                    item(key = "paginas") {
                        Paginacion(datos.pagina, datos.paginas) { pagina ->
                            viewModel.irAPagina(pagina)
                            scope.launch { lista.scrollToItem(INDICE_FILTROS_LEADS) }
                        }
                    }
                }
            }
        }
        sinPermiso != null -> Column(
            Modifier.fillMaxSize().background(EstuColores.Slate50).padding(horizontal = 16.dp, vertical = 32.dp),
        ) {
            Encabezado(onSeccion)
            TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true) { TextoVacio(sinPermiso) }
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }

    if (estado.confirmarReenvio) {
        DialogoConfirmar(
            texto = textoConfirmarReenvio(estado.seleccion.size),
            onAceptar = viewModel::confirmarReenvio,
            onCancelar = viewModel::cancelarReenvio,
        )
    }
}

@Composable
private fun Encabezado(onSeccion: (SeccionPanel) -> Unit) {
    Column {
        EncabezadoPanel(
            titulo = "Solicitudes de información",
            texto = "Las solicitudes que mandaron los estudiantes a los institutos, con su " +
                "consentimiento. Se ve cuándo hubo contacto, pero no el texto de los mensajes.",
        )
        PestanasPanel(
            elegida = SeccionPanel.Solicitudes,
            porRevisar = 0,
            alertas = 0,
            onElegir = onSeccion,
            modifier = Modifier.padding(top = 16.dp, bottom = 12.dp),
        )
    }
}

@Composable
private fun Filtros(datos: LeadsPanel, estado: LeadsUiState, viewModel: LeadsViewModel) {
    val foco = LocalFocusManager.current
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true, relleno = 16.dp) {
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            datos.estados.forEach { opcion ->
                ChipFiltro(
                    texto = opcion.etiqueta,
                    activo = opcion.valor == estado.filtros.estado,
                    onClick = { viewModel.elegirEstado(opcion.valor) },
                )
            }
        }
        OutlinedTextField(
            value = estado.textoBuscador,
            onValueChange = viewModel::cambiarBuscador,
            placeholder = { Text("Carrera, instituto o correo…", style = estilo(14), color = EstuColores.Slate400) },
            leadingIcon = { Icon(Icons.Outlined.Search, null, modifier = Modifier.size(16.dp)) },
            trailingIcon = if (estado.textoBuscador.isEmpty()) {
                null
            } else {
                {
                    IconButton(onClick = viewModel::limpiarBuscador) {
                        Icon(Icons.Outlined.Close, "Borrar búsqueda", modifier = Modifier.size(16.dp))
                    }
                }
            },
            singleLine = true,
            textStyle = estilo(14),
            shape = CircleShape,
            colors = coloresCampo(),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = {
                foco.clearFocus()
                viewModel.buscar()
            }),
            modifier = Modifier
                .padding(top = 12.dp)
                .fillMaxWidth()
                .semantics { contentDescription = "Buscar solicitudes" },
        )
        Row(
            Modifier.padding(top = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text("Ordenar", style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate500)
            SelectorPildora(
                opciones = datos.ordenes.map { it.valor to it.etiqueta },
                elegida = estado.filtros.orden,
                descripcion = "Ordenar",
                onElegir = viewModel::elegirOrden,
            )
        }
    }
}

/** El total y, si hay solicitudes que no salieron, el reenvío. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Seleccion(datos: LeadsPanel, estado: LeadsUiState, viewModel: LeadsViewModel) {
    val reenviables = reenviables(datos.leads)
    val cantidad = estado.seleccion.size
    val libre = !estado.reenviando && !estado.cargando
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(textoTotalLeads(datos.total), style = estilo(13, FontWeight.SemiBold), color = EstuColores.Slate600)
            if (estado.cargando) {
                CircularProgressIndicator(Modifier.size(18.dp), color = EstuColores.Brand600, strokeWidth = 2.dp)
            }
        }
        if (reenviables.isNotEmpty()) {
            val todas = cantidad == reenviables.size
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                BotonPanel(
                    texto = if (todas) "Desmarcar todas" else "Marcar todas",
                    variante = VarianteAccion.Neutro,
                    habilitado = libre,
                    onClick = { viewModel.marcarTodas(!todas) },
                )
                BotonPanel(
                    texto = "Reenviar (${textoSeleccion(cantidad)})",
                    icono = Icons.AutoMirrored.Outlined.Send,
                    variante = VarianteAccion.Ok,
                    habilitado = cantidad > 0 && libre,
                    enviando = estado.reenviando,
                    onClick = viewModel::reenviar,
                )
            }
        }
    }
}

@Composable
private fun TarjetaLead(
    lead: LeadPanel,
    estado: LeadsUiState,
    onMarcar: (Boolean) -> Unit,
    onDetalle: () -> Unit,
) {
    TarjetaFicha(
        Modifier.fillMaxWidth().alpha(if (estado.cargando) 0.5f else 1f),
        bordeBlanco = true,
        relleno = 16.dp,
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            Column(
                Modifier
                    .weight(1f)
                    .clickable(role = Role.Button, onClickLabel = "Ver la solicitud", onClick = onDetalle),
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Text("#${lead.id}", style = estilo(12, FontWeight.Bold), color = EstuColores.Slate500)
                    EstadoConsulta(lead.estado, lead.estadoNombre)
                }
                Text(
                    lead.carrera,
                    style = estilo(16, FontWeight.SemiBold),
                    color = EstuColores.Slate900,
                    modifier = Modifier.padding(top = 8.dp),
                )
                Text(lead.instituto, style = estilo(14), color = EstuColores.Slate600)
                Text(
                    textoEstudiante(lead),
                    style = estilo(13),
                    color = if (lead.email == null) EstuColores.Slate500 else EstuColores.Slate700,
                    modifier = Modifier.padding(top = 6.dp),
                )
            }
            if (lead.sePuedeReenviar) {
                Checkbox(
                    checked = lead.id in estado.seleccion,
                    onCheckedChange = onMarcar,
                    enabled = !estado.reenviando && !estado.cargando,
                    colors = CheckboxDefaults.colors(
                        checkedColor = EstuColores.Indigo600,
                        uncheckedColor = EstuColores.Slate400,
                    ),
                    modifier = Modifier.semantics { contentDescription = "Seleccionar la solicitud ${lead.id}" },
                )
            }
        }
        Column(Modifier.padding(top = 10.dp, bottom = 12.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Dato("Mensajes", lead.cantidadMensajes.toString())
            Dato("Última actividad", fechaHoraDosDigitos(lead.ultimaActividad))
            Dato("1.ª respuesta del instituto", lead.primeraRespuesta ?: "—")
        }
        BotonPanel(texto = "Ver detalle", variante = VarianteAccion.Neutro, onClick = onDetalle)
    }
}

@Composable
private fun Dato(nombre: String, valor: String) {
    Text("$nombre: $valor", style = estilo(12), color = EstuColores.Slate500)
}
