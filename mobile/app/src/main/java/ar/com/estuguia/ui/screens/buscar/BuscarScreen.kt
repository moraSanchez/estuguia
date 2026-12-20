package ar.com.estuguia.ui.screens.buscar

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.Layers
import androidx.compose.material.icons.outlined.LocalFireDepartment
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.SearchOff
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.OpcionesBuscador
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.EtiquetaGestion
import ar.com.estuguia.ui.componentes.FormaBoton
import ar.com.estuguia.ui.componentes.FormaCaja
import ar.com.estuguia.ui.componentes.FormaTarjeta
import ar.com.estuguia.ui.componentes.InsigniasPopularidad
import ar.com.estuguia.ui.componentes.LogoIniciales
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.componentes.Pildora
import ar.com.estuguia.ui.componentes.PuntoVerde
import ar.com.estuguia.ui.componentes.fondoCielo
import ar.com.estuguia.ui.formato.nombreModalidad
import ar.com.estuguia.ui.formato.numeroDecimal
import ar.com.estuguia.ui.formato.plural
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter
import ar.com.estuguia.ui.theme.PlusJakartaSans

/** Buscador de carreras (`web/buscar.html`). */
@Composable
fun BuscarScreen(viewModel: BuscarViewModel = viewModel(factory = BuscarViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    val foco = LocalFocusManager.current
    val scroll = rememberScrollState()
    // Como la web, que recarga la página: cada página nueva empieza arriba.
    LaunchedEffect(estado.pagina) { if (estado.pagina > 1 || scroll.value > 0) scroll.scrollTo(0) }

    Column(
        Modifier
            .fillMaxSize()
            .background(EstuColores.FondoIndigoSuave)
            .verticalScroll(scroll),
    ) {
        Encabezado(
            texto = estado.texto,
            onTexto = viewModel::cambiarTexto,
            onBuscar = {
                foco.clearFocus()
                viewModel.aplicarTexto()
            },
        )
        Column(
            Modifier.padding(start = 16.dp, end = 16.dp, top = 40.dp, bottom = 40.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            BotonFiltros(activos = estado.busqueda.hayFiltros, onClick = viewModel::abrirPanel)
            Spacer(Modifier.height(8.dp))
            Resultados(estado, navegacion, viewModel)
        }
        PiePagina()
    }

    val opciones = estado.opciones
    if (estado.panelAbierto && opciones != null) {
        PanelFiltros(
            opciones = opciones,
            estado = estado,
            onAlternar = viewModel::alternar,
            onArea = viewModel::elegirArea,
            onAplicar = viewModel::aplicarFiltros,
            onLimpiar = viewModel::limpiar,
            onCerrar = viewModel::cerrarPanel,
        )
    }
}

private fun estilo(tamanio: Int, peso: FontWeight = FontWeight.Normal, alto: Float = 1.5f) =
    TextStyle(fontFamily = Inter, fontWeight = peso, fontSize = tamanio.sp, lineHeight = (tamanio * alto).sp)

private fun estiloDisplay(tamanio: Int, peso: FontWeight = FontWeight.ExtraBold, alto: Float = 1.25f) =
    TextStyle(fontFamily = PlusJakartaSans, fontWeight = peso, fontSize = tamanio.sp, lineHeight = (tamanio * alto).sp)

@Composable
private fun Encabezado(texto: String, onTexto: (String) -> Unit, onBuscar: () -> Unit) {
    Column(
        Modifier.fillMaxWidth().fondoCielo().padding(horizontal = 16.dp, vertical = 48.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(Icons.Outlined.Layers, null, tint = EstuColores.Indigo600, modifier = Modifier.size(14.dp))
            Text(
                "CATÁLOGO TERCIARIO VERIFICADO · CABA Y GBA",
                style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                color = EstuColores.Indigo600,
            )
        }
        Text(
            "Buscá tu carrera terciaria",
            style = estiloDisplay(30).copy(letterSpacing = (-0.5).sp),
            color = EstuColores.Slate900,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 8.dp),
        )
        Text(
            "Tecnicaturas superiores y profesorados con fuente oficial y fecha de verificación.",
            style = estilo(14),
            color = EstuColores.Slate600,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 8.dp).widthIn(max = 576.dp),
        )
        Row(
            Modifier
                .padding(top = 24.dp)
                .fillMaxWidth()
                .clip(CircleShape)
                .background(Color.White, CircleShape)
                .border(1.dp, EstuColores.Slate200, CircleShape)
                .padding(8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Icon(
                Icons.Outlined.Search,
                null,
                tint = EstuColores.Brand500,
                modifier = Modifier.padding(start = 12.dp).size(20.dp),
            )
            BasicTextField(
                value = texto,
                onValueChange = onTexto,
                singleLine = true,
                textStyle = estilo(14).copy(color = EstuColores.Slate800),
                cursorBrush = SolidColor(EstuColores.Brand600),
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                keyboardActions = KeyboardActions(onSearch = { onBuscar() }),
                modifier = Modifier.weight(1f).padding(vertical = 8.dp),
                decorationBox = { campo ->
                    if (texto.isEmpty()) {
                        Text(
                            "Carrera, instituto o localidad (ej. Enfermería, Morón)",
                            style = estilo(14),
                            color = EstuColores.Slate400,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    campo()
                },
            )
            BotonPrincipal(texto = "Buscar", onClick = onBuscar, icono = null)
        }
    }
}

@Composable
private fun BotonFiltros(activos: Boolean, onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        shape = FormaCaja,
        color = Color.White,
        border = BorderStroke(1.dp, EstuColores.Slate200),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Outlined.Tune, null, tint = EstuColores.Indigo600, modifier = Modifier.size(16.dp))
            Text(
                if (activos) "Filtros · activos" else "Filtros",
                style = estiloDisplay(14, FontWeight.Bold),
                color = EstuColores.Slate900,
            )
        }
    }
}

@Composable
private fun Resultados(estado: BuscarUiState, navegacion: Navegacion, viewModel: BuscarViewModel) {
    if (estado.error) {
        ErrorCarga(onReintentar = viewModel::reintentar, modifier = Modifier.height(320.dp))
        return
    }
    // Total y orden.
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            PuntoVerde()
            Text(
                buildAnnotatedString {
                    withStyle(SpanStyle(fontWeight = FontWeight.Bold, color = EstuColores.Slate900)) {
                        append("${estado.total} ${plural(estado.total, "carrera")}")
                    }
                    val institutos = estado.grupos.size
                    if (institutos > 0) {
                        append(" en $institutos ${plural(institutos, "instituto")} (esta página)")
                    }
                },
                style = estilo(14),
                color = EstuColores.Slate600,
            )
        }
        estado.opciones?.let { opciones ->
            SelectorOrden(opciones, estado.busqueda.orden, viewModel::ordenar)
        }
    }

    if (estado.tendencia.isNotEmpty()) {
        Column(
            Modifier
                .fillMaxWidth()
                .clip(FormaTarjeta)
                .background(Color.White, FormaTarjeta)
                .border(1.dp, EstuColores.Slate200, FormaTarjeta)
                .padding(16.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Icon(
                    Icons.Outlined.LocalFireDepartment,
                    null,
                    tint = EstuColores.Amber700,
                    modifier = Modifier.size(14.dp),
                )
                Text(
                    "EN TENDENCIA EN ${estado.zonaTendencia?.nombre.orEmpty().uppercase()}",
                    style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                    color = EstuColores.Amber700,
                )
            }
            Row(
                Modifier.padding(top = 12.dp).horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                estado.tendencia.forEach { carrera ->
                    Column(
                        Modifier
                            .widthIn(max = 256.dp)
                            .clip(FormaCaja)
                            .background(EstuColores.Amber50.copy(alpha = 0.6f))
                            .border(1.dp, EstuColores.Amber100, FormaCaja)
                            .clickable { navegacion.fichaCarrera(carrera.id) }
                            .padding(horizontal = 14.dp, vertical = 8.dp),
                    ) {
                        Text(
                            carrera.nombre,
                            style = estilo(14, FontWeight.SemiBold),
                            color = EstuColores.Slate900,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                        Text(
                            carrera.instituto.nombre,
                            style = estilo(11),
                            color = EstuColores.Slate500,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
            }
        }
    }

    if (estado.filtrosInvalidos) {
        Text(
            "Algún filtro no es válido y se ignoró.",
            style = estilo(12, FontWeight.SemiBold),
            color = EstuColores.Amber800,
            modifier = Modifier
                .fillMaxWidth()
                .background(EstuColores.Amber50, FormaCaja)
                .border(1.dp, EstuColores.Amber200, FormaCaja)
                .padding(12.dp),
        )
    }

    if (estado.cargando) {
        Box(Modifier.fillMaxWidth().padding(vertical = 48.dp), contentAlignment = Alignment.Center) {
            CircularProgressIndicator(color = EstuColores.Brand600, modifier = Modifier.size(32.dp))
        }
        return
    }

    if (estado.grupos.isEmpty()) {
        SinResultados(onQuitarFiltros = viewModel::limpiar)
    }
    estado.grupos.forEach { grupo -> TarjetaInstituto(grupo, navegacion) }

    if (estado.paginas > 1) {
        Row(
            Modifier.fillMaxWidth().padding(top = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (estado.pagina > 1) Chip("← Anterior") { viewModel.irAPagina(estado.pagina - 1) }
            Text("Página ${estado.pagina} de ${estado.paginas}", style = estilo(14), color = EstuColores.Slate500)
            if (estado.pagina < estado.paginas) Chip("Siguiente →") { viewModel.irAPagina(estado.pagina + 1) }
        }
    }
}

/** `.chip` de la web. */
@Composable
private fun Chip(texto: String, onClick: () -> Unit) {
    Text(
        texto,
        style = estilo(13, FontWeight.SemiBold),
        color = EstuColores.Slate600,
        modifier = Modifier
            .clip(CircleShape)
            .background(Color.White, CircleShape)
            .border(1.dp, EstuColores.Slate200, CircleShape)
            .clickable(onClick = onClick)
            .padding(horizontal = 15.dp, vertical = 7.dp),
    )
}

@Composable
private fun SelectorOrden(opciones: OpcionesBuscador, orden: String, onOrden: (String) -> Unit) {
    var abierto by remember { mutableStateOf(false) }
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Ordenar por", style = estilo(14), color = EstuColores.Slate600)
        Box {
            Row(
                Modifier
                    .clip(CircleShape)
                    .background(Color.White, CircleShape)
                    .border(1.dp, EstuColores.Slate200, CircleShape)
                    .clickable { abierto = true }
                    .padding(start = 12.dp, end = 8.dp, top = 6.dp, bottom = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Text(
                    opciones.ordenes.firstOrNull { it.valor == orden }?.etiqueta ?: orden,
                    style = estilo(14),
                    color = EstuColores.Slate800,
                )
                Icon(Icons.Outlined.ExpandMore, null, tint = EstuColores.Slate500, modifier = Modifier.size(18.dp))
            }
            DropdownMenu(expanded = abierto, onDismissRequest = { abierto = false }, containerColor = Color.White) {
                opciones.ordenes.forEach { opcion ->
                    DropdownMenuItem(
                        text = {
                            Text(
                                opcion.etiqueta,
                                style = estilo(14, if (opcion.valor == orden) FontWeight.SemiBold else FontWeight.Normal),
                                color = if (opcion.valor == orden) EstuColores.Brand600 else EstuColores.Slate800,
                            )
                        },
                        onClick = {
                            abierto = false
                            if (opcion.valor != orden) onOrden(opcion.valor)
                        },
                    )
                }
            }
        }
    }
}

@Composable
private fun SinResultados(onQuitarFiltros: () -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .clip(FormaTarjeta)
            .background(Color.White, FormaTarjeta)
            .border(1.dp, EstuColores.Slate200, FormaTarjeta)
            .padding(40.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(
            Modifier.size(56.dp).background(EstuColores.Indigo50, FormaCaja),
            contentAlignment = Alignment.Center,
        ) {
            Icon(Icons.Outlined.SearchOff, null, tint = EstuColores.Indigo600, modifier = Modifier.size(24.dp))
        }
        Text(
            "No encontramos carreras con esos filtros",
            style = estiloDisplay(16, FontWeight.Bold),
            color = EstuColores.Slate900,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 16.dp),
        )
        Text(
            "Probá quitar algún filtro o ampliar la zona.",
            style = estilo(14),
            color = EstuColores.Slate500,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 4.dp),
        )
        Text(
            "Quitar filtros",
            style = estilo(14, FontWeight.SemiBold),
            color = EstuColores.Brand600,
            modifier = Modifier
                .padding(top = 16.dp)
                .clip(CircleShape)
                .background(Color.White, CircleShape)
                .border(1.dp, EstuColores.Slate200, CircleShape)
                .clickable(onClick = onQuitarFiltros)
                .padding(horizontal = 20.dp, vertical = 8.dp),
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TarjetaInstituto(grupo: GrupoInstituto, navegacion: Navegacion) {
    val instituto = grupo.instituto
    Column(
        Modifier
            .fillMaxWidth()
            .clip(FormaTarjeta)
            .background(Color.White, FormaTarjeta)
            .border(1.dp, EstuColores.Slate200, FormaTarjeta)
            .padding(20.dp),
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(14.dp)) {
            LogoIniciales(instituto.nombre)
            Column(Modifier.weight(1f)) {
                Text(
                    instituto.nombre,
                    style = estiloDisplay(18, FontWeight.Bold, 1.375f),
                    color = EstuColores.Slate900,
                    modifier = Modifier.clickable { navegacion.fichaInstituto(instituto.id) },
                )
                grupo.ubicacion?.let { UbicacionInstituto(it.localidad, it.partido) }
            }
        }
        FlowRow(
            Modifier.padding(top = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            EtiquetaGestion(instituto.gestion, instituto.gestionNombre)
            if (instituto.convenioActivo) {
                Pildora("Convenio · recibe consultas", EstuColores.Indigo50, EstuColores.Indigo600)
            }
        }
        Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            grupo.carreras.forEach { carrera -> FilaCarrera(carrera) { navegacion.fichaCarrera(carrera.id) } }
        }
    }
}

/**
 * «Localidad · Partido» siempre en una línea, con el pin a su altura. Si no
 * entra se acorta la localidad, así el partido o la comuna se lee entero.
 */
@Composable
private fun UbicacionInstituto(localidad: String, partido: String) {
    Row(
        Modifier.padding(top = 4.dp).semantics(mergeDescendants = true) { },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(
            Icons.Outlined.Place,
            contentDescription = null,
            tint = EstuColores.Slate500,
            modifier = Modifier.padding(end = 4.dp).size(14.dp),
        )
        Text(
            localidad,
            style = estilo(13),
            color = EstuColores.Slate500,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f, fill = false),
        )
        Text(
            " · $partido",
            style = estilo(13),
            color = EstuColores.Slate500,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun FilaCarrera(carrera: CarreraLista, onFicha: () -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .background(EstuColores.Slate50.copy(alpha = 0.7f), FormaCaja)
            .border(1.dp, EstuColores.Slate100, FormaCaja)
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            InsigniasPopularidad(carrera.insigniaGuardada, carrera.insigniaTendencia)
            Text(carrera.nombre, style = estilo(14, FontWeight.SemiBold), color = EstuColores.Slate900)
            Text(
                buildAnnotatedString {
                    append("${numeroDecimal(carrera.duracionAnios)} años · ${carrera.area.nombre}")
                    carrera.modalidades.forEach { append(" · ${nombreModalidad(it)}") }
                    if (carrera.pendienteDeActualizacion) {
                        withStyle(SpanStyle(color = EstuColores.Amber700, fontWeight = FontWeight.SemiBold)) {
                            append("  · Información pendiente de actualización")
                        }
                    }
                },
                style = estilo(12),
                color = EstuColores.Slate500,
            )
        }
        Surface(
            onClick = onFicha,
            shape = FormaBoton,
            color = EstuColores.Indigo600,
            contentColor = Color.White,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text(
                "Ver ficha",
                style = estilo(12, FontWeight.SemiBold),
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
            )
        }
    }
}

/** Panel de filtros (`#sidebar-filtros`), que en celular sube desde abajo. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PanelFiltros(
    opciones: OpcionesBuscador,
    estado: BuscarUiState,
    onAlternar: (String, String) -> Unit,
    onArea: (Int?) -> Unit,
    onAplicar: () -> Unit,
    onLimpiar: () -> Unit,
    onCerrar: () -> Unit,
) {
    val hoja = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val borrador = estado.borrador
    ModalBottomSheet(
        onDismissRequest = onCerrar,
        sheetState = hoja,
        containerColor = Color.White,
        scrimColor = EstuColores.Slate900.copy(alpha = 0.45f),
        dragHandle = null,
    ) {
        Column(
            Modifier
                .verticalScroll(rememberScrollState())
                .navigationBarsPadding()
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Filtros", style = estiloDisplay(16, FontWeight.Bold), color = EstuColores.Slate900)
                Spacer(Modifier.weight(1f))
                Text(
                    "Limpiar",
                    style = estilo(12, FontWeight.SemiBold),
                    color = EstuColores.Brand600,
                    modifier = Modifier.clickable(onClick = onLimpiar).padding(4.dp),
                )
                Spacer(Modifier.size(8.dp))
                IconButton(
                    onClick = onCerrar,
                    modifier = Modifier.size(32.dp).background(EstuColores.Slate100, CircleShape),
                ) {
                    Icon(
                        Icons.Outlined.Close,
                        contentDescription = "Cerrar filtros",
                        tint = EstuColores.Slate600,
                        modifier = Modifier.size(16.dp),
                    )
                }
            }

            opciones.grupos.forEach { grupo ->
                Column {
                    TituloGrupo(grupo.titulo)
                    grupo.opciones.forEach { opcion ->
                        val marcada = borrador.estaMarcada(grupo.nombre, opcion.valor)
                        FilaFiltro(
                            modifier = Modifier.toggleable(
                                value = marcada,
                                role = Role.Checkbox,
                                onValueChange = { onAlternar(grupo.nombre, opcion.valor) },
                            ),
                            control = {
                                Checkbox(
                                    checked = marcada,
                                    onCheckedChange = null,
                                    colors = CheckboxDefaults.colors(
                                        checkedColor = EstuColores.Indigo600,
                                        uncheckedColor = EstuColores.Slate400,
                                    ),
                                    modifier = Modifier.size(16.dp),
                                )
                            },
                            texto = opcion.etiqueta,
                        )
                    }
                }
            }

            if (opciones.areas.isNotEmpty()) {
                Column {
                    TituloGrupo("Área de estudio")
                    FilaArea("Todas", null, borrador.area == null) { onArea(null) }
                    opciones.areas.forEach { area ->
                        FilaArea(area.nombre, area.cantidad, borrador.area == area.id) { onArea(area.id) }
                    }
                }
            }

            BotonPrincipal(texto = "Aplicar filtros", onClick = onAplicar, icono = null, modifier = Modifier.fillMaxWidth())
            Column {
                HorizontalDivider(color = EstuColores.Slate100)
                Text(
                    "El orden depende solo de tus filtros: los convenios no compran posiciones.",
                    style = estilo(11, alto = 1.375f),
                    color = EstuColores.Slate400,
                    modifier = Modifier.padding(top = 12.dp),
                )
            }
        }
    }
}

@Composable
private fun TituloGrupo(titulo: String) {
    Text(
        titulo.uppercase(),
        style = estilo(11, FontWeight.Bold).copy(letterSpacing = 0.55.sp),
        color = EstuColores.Slate400,
        modifier = Modifier.padding(bottom = 6.dp),
    )
}

@Composable
private fun FilaArea(nombre: String, cantidad: Int?, elegida: Boolean, onElegir: () -> Unit) {
    FilaFiltro(
        modifier = Modifier.selectable(selected = elegida, role = Role.RadioButton, onClick = onElegir),
        control = {
            RadioButton(
                selected = elegida,
                onClick = null,
                colors = RadioButtonDefaults.colors(
                    selectedColor = EstuColores.Indigo600,
                    unselectedColor = EstuColores.Slate400,
                ),
                modifier = Modifier.size(16.dp),
            )
        },
        texto = nombre,
        extra = cantidad?.toString(),
    )
}

/** `.filtro-check`. */
@Composable
private fun FilaFiltro(
    modifier: Modifier,
    control: @Composable () -> Unit,
    texto: String,
    extra: String? = null,
) {
    Row(
        Modifier
            .fillMaxWidth()
            .clip(FormaBoton)
            .then(modifier)
            .padding(horizontal = 10.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        control()
        Text(texto, style = estilo(14), color = EstuColores.Slate700, modifier = Modifier.weight(1f))
        if (extra != null) Text(extra, style = estilo(11), color = EstuColores.Slate400)
    }
}
