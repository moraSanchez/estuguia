package ar.com.estuguia.ui.screens.admin

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Search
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
import ar.com.estuguia.data.model.ConvenioPanel
import ar.com.estuguia.data.model.InstitutoPanel
import ar.com.estuguia.data.model.Opcion
import ar.com.estuguia.data.model.PaginaRegistros
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.Pildora
import ar.com.estuguia.ui.componentes.SelectorPildora
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.componentes.coloresCampo
import ar.com.estuguia.ui.formato.fechaDosDigitos
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.theme.EstuColores
import kotlinx.coroutines.launch

/** Posición de los filtros en la lista: encabezado, filtros. */
private const val INDICE_FILTROS_REGISTROS = 1

/** Un filtro de la lista: la primera opción, vacía, los trae todos. */
private data class FiltroLista(val clave: String, val todos: String, val opciones: List<Opcion>)

/** Los institutos, como su lista en el Django Admin. */
@Composable
fun InstitutosScreen(
    onSeccion: (SeccionPanel) -> Unit,
    onEditar: (Int) -> Unit,
    onAgregar: () -> Unit,
    viewModel: InstitutosViewModel = viewModel(factory = InstitutosViewModel.Factory),
) {
    ListaRegistros(
        viewModel = viewModel,
        seccion = SeccionPanel.Institutos,
        texto = "Los datos de cada instituto y sus sedes. Cada cambio pide su fuente y queda auditado.",
        buscador = "Nombre, CUE o CUE-anexo…",
        singular = "instituto",
        filtros = { datos ->
            listOf(
                FiltroLista("gestion", "Toda gestión", datos.gestiones),
                FiltroLista(
                    "convenio", "Con o sin convenio",
                    listOf(Opcion("1", "Con convenio activo"), Opcion("0", "Sin convenio activo")),
                ),
            )
        },
        onSeccion = onSeccion,
        onAgregar = onAgregar,
    ) { datos, opaco ->
        items(datos.institutos, key = { "registro-${it.id}" }) { instituto ->
            TarjetaInstituto(instituto, opaco) { onEditar(instituto.id) }
        }
    }
}

/** Los convenios, como su lista en el Django Admin. */
@Composable
fun ConveniosScreen(
    onSeccion: (SeccionPanel) -> Unit,
    onEditar: (Int) -> Unit,
    onAgregar: () -> Unit,
    viewModel: ConveniosViewModel = viewModel(factory = ConveniosViewModel.Factory),
) {
    ListaRegistros(
        viewModel = viewModel,
        seccion = SeccionPanel.Convenios,
        texto = "Los acuerdos con los institutos y su suscripción. Cada cambio queda auditado.",
        buscador = "Instituto o correo de contacto…",
        singular = "convenio",
        filtros = { datos ->
            listOf(
                FiltroLista("tipo", "Todo tipo", datos.tipos),
                FiltroLista("estado", "Todo estado", datos.estados),
                FiltroLista("plan", "Todo plan", datos.planes),
                FiltroLista("suscripcion", "Toda suscripción", datos.estadosSuscripcion),
                FiltroLista(
                    "cancela", "Al vencer: todos",
                    listOf(Opcion("1", "Pasa al Básico al vencer"), Opcion("0", "No pasa al Básico")),
                ),
            )
        },
        onSeccion = onSeccion,
        onAgregar = onAgregar,
    ) { datos, opaco ->
        items(datos.convenios, key = { "registro-${it.id}" }) { convenio ->
            TarjetaConvenio(convenio, opaco) { onEditar(convenio.id) }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun <P : PaginaRegistros> ListaRegistros(
    viewModel: RegistrosViewModel<P>,
    seccion: SeccionPanel,
    texto: String,
    buscador: String,
    singular: String,
    filtros: (P) -> List<FiltroLista>,
    onSeccion: (SeccionPanel) -> Unit,
    onAgregar: () -> Unit,
    tarjetas: LazyListScope.(datos: P, opacidad: Float) -> Unit,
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

    val encabezado: @Composable () -> Unit = {
        Column {
            EncabezadoPanel(titulo = seccion.etiqueta, texto = texto)
            PestanasPanel(
                elegida = seccion,
                porRevisar = 0,
                alertas = 0,
                onElegir = onSeccion,
                modifier = Modifier.padding(top = 16.dp, bottom = 12.dp),
            )
        }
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
                // Si cambia el orden, actualizar INDICE_FILTROS_REGISTROS.
                item(key = "encabezado") { encabezado() }
                item(key = "filtros") { Filtros(buscador, filtros(datos), datos, estado, viewModel) }
                item(key = "total") {
                    Row(
                        Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        Text(
                            "${datos.total} ${if (datos.total == 1) singular else "${singular}s"}",
                            style = estilo(13, FontWeight.SemiBold),
                            color = EstuColores.Slate600,
                        )
                        if (estado.cargando) {
                            CircularProgressIndicator(
                                Modifier.size(18.dp),
                                color = EstuColores.Brand600,
                                strokeWidth = 2.dp,
                            )
                        }
                        if (datos.puedeCrear) {
                            Row(Modifier.weight(1f), horizontalArrangement = Arrangement.End) {
                                BotonPanel(
                                    texto = "Agregar $singular",
                                    icono = Icons.Outlined.Add,
                                    variante = VarianteAccion.Ok,
                                    onClick = onAgregar,
                                )
                            }
                        }
                    }
                }
                if (datos.total == 0) {
                    item(key = "vacio") {
                        TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true) {
                            TextoVacio("No hay ${singular}s con estos filtros.")
                        }
                    }
                }
                tarjetas(datos, if (estado.cargando) 0.5f else 1f)
                if (datos.paginas > 1) {
                    item(key = "paginas") {
                        Paginacion(datos.pagina, datos.paginas) { pagina ->
                            viewModel.irAPagina(pagina)
                            scope.launch { lista.scrollToItem(INDICE_FILTROS_REGISTROS) }
                        }
                    }
                }
            }
        }
        sinPermiso != null -> Column(
            Modifier.fillMaxSize().background(EstuColores.Slate50).padding(horizontal = 16.dp, vertical = 32.dp),
        ) {
            encabezado()
            TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true) { TextoVacio(sinPermiso) }
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun <P : PaginaRegistros> Filtros(
    buscador: String,
    filtros: List<FiltroLista>,
    datos: P,
    estado: RegistrosUiState<P>,
    viewModel: RegistrosViewModel<P>,
) {
    val foco = LocalFocusManager.current
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true, relleno = 16.dp) {
        OutlinedTextField(
            value = estado.textoBuscador,
            onValueChange = viewModel::cambiarBuscador,
            placeholder = { Text(buscador, style = estilo(14), color = EstuColores.Slate400) },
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
            modifier = Modifier.fillMaxWidth().semantics { contentDescription = "Buscar" },
        )
        FlowRow(
            Modifier.padding(top = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            filtros.forEach { filtro ->
                SelectorPildora(
                    opciones = listOf("" to filtro.todos) + filtro.opciones.map { it.valor to it.etiqueta },
                    elegida = estado.filtros.valores[filtro.clave].orEmpty(),
                    descripcion = filtro.todos,
                    onElegir = { viewModel.filtrar(filtro.clave, it) },
                )
            }
        }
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
                onElegir = viewModel::ordenar,
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TarjetaInstituto(instituto: InstitutoPanel, opacidad: Float, onEditar: () -> Unit) {
    TarjetaRegistro(instituto.nombre, opacidad, onEditar) {
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Pildora(instituto.gestionNombre, EstuColores.Slate100, EstuColores.Slate600)
            if (instituto.convenioActivo) {
                Pildora("Convenio activo", EstuColores.Emerald50, EstuColores.Emerald700)
            }
        }
        val sedes = "${instituto.cantidadSedes} ${if (instituto.cantidadSedes == 1) "sede" else "sedes"}"
        Text(
            "CUE: ${instituto.cue.ifEmpty { "—" }} · $sedes",
            style = estilo(12),
            color = EstuColores.Slate500,
        )
        Text(textoVerificado(instituto.verificadoEn), style = estilo(12), color = EstuColores.Slate500)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TarjetaConvenio(convenio: ConvenioPanel, opacidad: Float, onEditar: () -> Unit) {
    TarjetaRegistro(convenio.institutoNombre, opacidad, onEditar) {
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Pildora(convenio.tipoNombre, EstuColores.Slate100, EstuColores.Slate600)
            if (convenio.estado == "vigente") {
                Pildora(convenio.estadoNombre, EstuColores.Emerald50, EstuColores.Emerald700)
            } else {
                Pildora(convenio.estadoNombre, EstuColores.Rose50, EstuColores.Rose700)
            }
        }
        Text("Desde el ${fechaDosDigitos(convenio.fechaInicio)}", style = estilo(12), color = EstuColores.Slate500)
        Text(textoPlan(convenio), style = estilo(12), color = EstuColores.Slate500)
    }
}

@Composable
private fun TarjetaRegistro(
    titulo: String,
    opacidad: Float,
    onEditar: () -> Unit,
    contenido: @Composable () -> Unit,
) {
    TarjetaFicha(
        Modifier
            .fillMaxWidth()
            .alpha(opacidad)
            .clickable(role = Role.Button, onClickLabel = "Abrir", onClick = onEditar),
        bordeBlanco = true,
        relleno = 16.dp,
    ) {
        Text(titulo, style = estilo(16, FontWeight.SemiBold), color = EstuColores.Slate900)
        Column(Modifier.padding(top = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) { contenido() }
    }
}
