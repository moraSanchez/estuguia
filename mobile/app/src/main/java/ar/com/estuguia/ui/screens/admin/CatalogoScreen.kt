package ar.com.estuguia.ui.screens.admin

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Link
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.CarreraRevision
import ar.com.estuguia.data.model.MensajePanel
import ar.com.estuguia.data.model.RevisionCatalogo
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.Casilla
import ar.com.estuguia.ui.componentes.ChipFiltro
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.Pildora
import ar.com.estuguia.ui.componentes.SelectorPildora
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.componentes.coloresCampo
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.theme.EstuColores
import kotlinx.coroutines.launch

/** Posición de los filtros en la lista: encabezado, tarjetas, filtros. */
private const val INDICE_FILTROS = 2

/**
 * `/panel/`: borradores y publicadas, con los mismos filtros, textos y
 * reglas que la web.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CatalogoScreen(
    onSeccion: (SeccionPanel) -> Unit,
    onEditar: (Int) -> Unit,
    onNueva: () -> Unit,
    viewModel: CatalogoViewModel = viewModel(factory = CatalogoViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val mensajero = LocalMensajero.current
    val lista = rememberLazyListState()
    val scope = rememberCoroutineScope()
    val uri = LocalUriHandler.current
    val abrir: (String) -> Unit = { url ->
        runCatching { uri.openUri(url) }
            .onFailure { mensajero.mostrar("No se pudo abrir el enlace.", TipoMensaje.Error) }
    }

    LaunchedEffect(viewModel) {
        viewModel.avisos.collect { mensajero.mostrar(it.texto, it.tipo) }
    }
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }

    val datos = estado.datos
    when {
        datos != null -> PullToRefreshBox(
            isRefreshing = estado.actualizando,
            onRefresh = viewModel::actualizar,
            modifier = Modifier.fillMaxSize().background(EstuColores.Slate50),
        ) {
            LazyColumn(
                state = lista,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 32.dp, bottom = 40.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                // Si cambia el orden, actualizar INDICE_FILTROS.
                item(key = "encabezado") {
                    Column {
                        EncabezadoPanel(
                            titulo = "Revisión del catálogo",
                            texto = "Nada se publica sin revisión. Completá los datos que faltan y publicá: la fecha " +
                                "de verificación se actualiza y el cambio queda auditado.",
                        )
                        PestanasPanel(
                            elegida = SeccionPanel.Catalogo,
                            porRevisar = datos.moderacionPorRevisar,
                            alertas = datos.alertas.abiertas,
                            onElegir = onSeccion,
                            modifier = Modifier.padding(top = 16.dp, bottom = 12.dp),
                        )
                        if (datos.puedeCrear) {
                            BotonPanel(
                                texto = "Nueva carrera",
                                icono = Icons.Outlined.Add,
                                variante = VarianteAccion.Ok,
                                onClick = onNueva,
                            )
                        }
                    }
                }
                item(key = "tarjetas") {
                    Column {
                        GrillaTarjetas(tarjetasCatalogo(datos.resumen, datos.alertas)) { tipo ->
                            val filtros = filtrosDe(tipo)
                            if (filtros == null) {
                                onSeccion(SeccionPanel.Monitoreo)
                            } else {
                                viewModel.abrirTarjeta(filtros)
                                scope.launch { lista.animateScrollToItem(INDICE_FILTROS) }
                            }
                        }
                        ListasParaPublicar(datos.resumen.listasParaPublicar)
                    }
                }
                item(key = "filtros") { Filtros(datos, estado, viewModel) }
                item(key = "seleccion") { Seleccion(datos, estado, viewModel) }
                if (datos.carreras.isEmpty()) {
                    item(key = "sin-carreras") {
                        TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true) {
                            TextoVacio("No hay carreras con estos filtros.")
                        }
                    }
                }
                items(datos.carreras, key = { it.id }) { carrera ->
                    TarjetaCarrera(
                        carrera = carrera,
                        estado = estado,
                        onMarcar = { viewModel.marcar(carrera.id, it) },
                        onPublicar = { viewModel.publicarUna(carrera.id) },
                        onEditar = { onEditar(carrera.id) },
                        onFuente = { abrir(carrera.fuente) },
                    )
                }
                item(key = "pie") {
                    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(
                            "Las carreras incompletas no se publican. Para editarlas, usá \"Completar datos\".",
                            style = estilo(12),
                            color = EstuColores.Slate500,
                        )
                        if (datos.paginas > 1) {
                            Paginacion(datos.pagina, datos.paginas) { pagina ->
                                viewModel.irAPagina(pagina)
                                scope.launch { lista.scrollToItem(INDICE_FILTROS) }
                            }
                        }
                    }
                }
            }
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }

    if (estado.mensajes.isNotEmpty()) DialogoMensajes(estado.mensajes, viewModel::cerrarMensajes)
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Filtros(datos: RevisionCatalogo, estado: CatalogoUiState, viewModel: CatalogoViewModel) {
    val foco = LocalFocusManager.current
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true, relleno = 16.dp) {
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            datos.estados.forEach { opcion ->
                ChipFiltro(
                    texto = "${opcion.etiqueta} ${opcion.cantidad ?: 0}",
                    activo = opcion.valor == estado.filtros.estado,
                    onClick = { viewModel.elegirEstado(opcion.valor) },
                )
            }
        }
        OutlinedTextField(
            value = estado.textoBuscador,
            onValueChange = viewModel::cambiarBuscador,
            placeholder = { Text("Carrera o instituto…", style = estilo(14), color = EstuColores.Slate400) },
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
                .semantics { contentDescription = "Buscar en el catálogo" },
        )
        FlowRow(
            Modifier.padding(top = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            itemVerticalAlignment = Alignment.CenterVertically,
        ) {
            Text("Ordenar", style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate500)
            SelectorPildora(
                opciones = datos.ordenes.map { it.valor to it.etiqueta },
                elegida = estado.filtros.orden,
                descripcion = "Ordenar",
                onElegir = viewModel::elegirOrden,
            )
        }
        Casilla(
            texto = AnnotatedString("Solo faltan datos"),
            marcada = estado.filtros.incompletas,
            onCambio = viewModel::cambiarIncompletas,
            modifier = Modifier.padding(top = 6.dp),
        )
    }
}

/** Seleccionar todas, el contador y el botón de publicar las marcadas. */
@Composable
private fun Seleccion(datos: RevisionCatalogo, estado: CatalogoUiState, viewModel: CatalogoViewModel) {
    val posibles = seleccionables(datos.carreras)
    val cantidad = estado.seleccion.size
    val libre = estado.enviando == null && !estado.cargando
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Casilla(
                texto = AnnotatedString("Seleccionar todas"),
                marcada = cantidad > 0 && cantidad == posibles.size,
                onCambio = viewModel::marcarTodas,
                habilitada = posibles.isNotEmpty() && libre,
                modifier = Modifier.weight(1f),
            )
            if (estado.cargando) {
                CircularProgressIndicator(Modifier.size(18.dp), color = EstuColores.Brand600, strokeWidth = 2.dp)
            }
            Text(textoSeleccion(cantidad), style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate500)
        }
        BotonPanel(
            texto = "Publicar y marcar verificadas hoy",
            icono = Icons.AutoMirrored.Outlined.Send,
            variante = VarianteAccion.Ok,
            habilitado = cantidad > 0 && libre,
            enviando = estado.enviando != null && estado.enviando.id == null,
            onClick = viewModel::publicarSeleccion,
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TarjetaCarrera(
    carrera: CarreraRevision,
    estado: CatalogoUiState,
    onMarcar: (Boolean) -> Unit,
    onPublicar: () -> Unit,
    onEditar: () -> Unit,
    onFuente: () -> Unit,
) {
    val accion = accionDe(carrera)
    val libre = estado.enviando == null && !estado.cargando
    TarjetaFicha(
        Modifier.fillMaxWidth().alpha(if (estado.cargando) 0.5f else 1f),
        bordeBlanco = true,
        relleno = 16.dp,
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            Column(Modifier.weight(1f)) {
                // Como en la web, el nombre también abre el editor.
                Text(
                    carrera.nombre,
                    style = estilo(16, FontWeight.SemiBold),
                    color = EstuColores.Slate900,
                    modifier = Modifier.clickable(role = Role.Button, onClickLabel = "Abrir el editor", onClick = onEditar),
                )
                if (carrera.titulo.isNotEmpty()) {
                    Text(carrera.titulo, style = estilo(12), color = EstuColores.Slate500)
                }
                Text(
                    carrera.instituto,
                    style = estilo(14),
                    color = EstuColores.Slate600,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
            if (accion == AccionCarrera.Publicar) {
                Checkbox(
                    checked = carrera.id in estado.seleccion,
                    onCheckedChange = onMarcar,
                    enabled = libre,
                    colors = CheckboxDefaults.colors(
                        checkedColor = EstuColores.Indigo600,
                        uncheckedColor = EstuColores.Slate400,
                    ),
                    modifier = Modifier.semantics { contentDescription = "Seleccionar ${carrera.nombre}" },
                )
            }
        }
        Fuente(carrera.fuente, onFuente)
        FlowRow(
            Modifier.padding(top = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            if (carrera.estado == "publicada") {
                Pildora(textoEstado(carrera), EstuColores.Emerald50, EstuColores.Emerald700)
            } else {
                Pildora(textoEstado(carrera), EstuColores.Slate100, EstuColores.Slate600)
            }
            if (carrera.faltan.isEmpty()) {
                Pildora(textoDatos(carrera), EstuColores.Emerald50, EstuColores.Emerald700)
            } else {
                Pildora(textoDatos(carrera), EstuColores.Amber50, EstuColores.Amber700)
            }
        }
        Box(Modifier.padding(top = 14.dp)) {
            if (accion == AccionCarrera.Publicar) {
                BotonPanel(
                    texto = accion.etiqueta,
                    variante = VarianteAccion.Ok,
                    habilitado = libre,
                    enviando = estado.enviando?.id == carrera.id,
                    onClick = onPublicar,
                )
            } else {
                BotonPanel(
                    texto = accion.etiqueta,
                    variante = if (accion == AccionCarrera.Completar) VarianteAccion.Aviso else VarianteAccion.Neutro,
                    onClick = onEditar,
                )
            }
        }
    }
}

@Composable
private fun Fuente(fuente: String, onAbrir: () -> Unit) {
    if (!fuenteEsEnlace(fuente)) {
        Text(
            "Fuente: ${textoFuente(fuente)}",
            style = estilo(12),
            color = EstuColores.Slate500,
            modifier = Modifier.padding(top = 6.dp),
        )
        return
    }
    Row(
        Modifier
            .clickable(role = Role.Button, onClickLabel = "Abrir la fuente", onClick = onAbrir)
            .heightIn(min = 36.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Icon(Icons.Outlined.Link, "Fuente", tint = EstuColores.Brand600, modifier = Modifier.size(14.dp))
        Text(textoFuente(fuente), style = estilo(12, FontWeight.Medium), color = EstuColores.Brand600, maxLines = 1)
    }
}

/** Los mensajes de una publicación con varias carreras, todos a la vista. */
@Composable
private fun DialogoMensajes(mensajes: List<MensajePanel>, onCerrar: () -> Unit) {
    AlertDialog(
        onDismissRequest = onCerrar,
        containerColor = Color.White,
        text = {
            Column(
                Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                mensajes.forEach { mensaje ->
                    val exito = tipoDe(mensaje) == TipoMensaje.Exito
                    Text(
                        mensaje.texto,
                        style = estilo(14, if (exito) FontWeight.SemiBold else FontWeight.Normal),
                        color = if (exito) EstuColores.Emerald700 else EstuColores.Amber700,
                    )
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onCerrar) {
                Text("Entendido", style = estilo(14, FontWeight.SemiBold), color = EstuColores.Brand600)
            }
        },
    )
}
