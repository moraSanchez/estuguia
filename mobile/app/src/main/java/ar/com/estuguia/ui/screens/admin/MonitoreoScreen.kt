package ar.com.estuguia.ui.screens.admin

import androidx.compose.foundation.background
import androidx.compose.foundation.border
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
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.OpenInNew
import androidx.compose.material.icons.outlined.Celebration
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.FileDownload
import androidx.compose.material.icons.outlined.Radar
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.AlertaCambio
import ar.com.estuguia.data.model.FuenteMonitoreo
import ar.com.estuguia.data.model.LineaCambio
import ar.com.estuguia.data.model.Opcion
import ar.com.estuguia.ui.componentes.CampoTexto
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ChipFiltro
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.Pildora
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.formato.fechaHoraDosDigitos
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstuColores
import kotlinx.coroutines.launch

/**
 * `/panel/monitoreo/`: las tarjetas, la bandeja de alertas de cambio y las
 * fuentes vigiladas, con los mismos filtros, textos y acciones que la web.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MonitoreoScreen(
    onSeccion: (SeccionPanel) -> Unit,
    onInstituto: (Int) -> Unit,
    viewModel: MonitoreoViewModel = viewModel(factory = MonitoreoViewModel.Factory),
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
    val fuentes = estado.fuentes
    val irAAlertas: () -> Unit = {
        viewModel.elegirFiltro(FILTRO_ALERTAS_INICIAL)
        scope.launch { lista.animateScrollToItem(INDICE_ALERTAS) }
    }
    when {
        datos != null && fuentes != null -> PullToRefreshBox(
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
                // Si cambia el orden, actualizar INDICE_ALERTAS e indiceFuentes.
                item(key = "encabezado") {
                    Column {
                        EncabezadoPanel(
                            titulo = "Monitoreo de fuentes",
                            texto = "Revisá el estado de los sitios web oficiales de los institutos y las alertas de " +
                                "cambios detectados. Nada se publica solo: verificá el dato en el sitio oficial, " +
                                "actualizá la carrera si hace falta y marcá la alerta como revisada.",
                        )
                        PestanasPanel(
                            elegida = SeccionPanel.Monitoreo,
                            porRevisar = datos.moderacionPorRevisar,
                            alertas = datos.resumen.abiertas,
                            onElegir = onSeccion,
                            modifier = Modifier.padding(top = 16.dp, bottom = 12.dp),
                        )
                    }
                }
                item(key = "tarjetas") {
                    GrillaTarjetas(
                        tarjetasMonitoreo(datos),
                        esEnlace = { it != TipoTarjeta.Corrida },
                    ) { tipo ->
                        val estadoFuentes = estadoFuentesDe(tipo)
                        if (estadoFuentes == null) {
                            irAAlertas()
                        } else {
                            viewModel.elegirEstadoFuentes(estadoFuentes)
                            scope.launch { lista.animateScrollToItem(indiceFuentes(datos)) }
                        }
                    }
                }
                item(key = "titulo-alertas") {
                    TituloAlertas(datos.filtros, estado.filtro, estado.cargando, viewModel::elegirFiltro)
                }
                if (datos.alertas.isEmpty()) {
                    item(key = "sin-alertas") { SinAlertas() }
                }
                items(datos.alertas, key = { "alerta-${it.id}" }) { alerta ->
                    TarjetaAlerta(
                        alerta = alerta,
                        estado = estado,
                        onInstituto = { onInstituto(alerta.institutoId) },
                        onUrl = { abrir(alerta.url) },
                        viewModel = viewModel,
                    )
                }
                if (datos.paginas > 1) {
                    item(key = "paginas") {
                        Paginacion(datos.pagina, datos.paginas) { pagina ->
                            viewModel.irAPagina(pagina)
                            scope.launch { lista.scrollToItem(INDICE_ALERTAS) }
                        }
                    }
                }
                item(key = "titulo-fuentes") { TituloFuentes(fuentes.estados, estado, viewModel) }
                if (fuentes.fuentes.isEmpty()) {
                    item(key = "sin-fuentes") { SinFuentes(fuentes.estado, estado, viewModel::importar) }
                }
                items(fuentes.fuentes, key = { "fuente-${it.id}" }) { fuente ->
                    TarjetaFuente(
                        fuente = fuente,
                        estado = estado,
                        onUrl = { abrir(fuente.url) },
                        onAlertas = irAAlertas,
                        onChequear = { viewModel.chequear(fuente.id) },
                    )
                }
                if (fuentes.paginas > 1) {
                    item(key = "paginas-fuentes") {
                        Paginacion(fuentes.pagina, fuentes.paginas) { pagina ->
                            viewModel.irAPaginaFuentes(pagina)
                            scope.launch { lista.scrollToItem(indiceFuentes(datos)) }
                        }
                    }
                }
            }
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }
}

@Composable
private fun TituloAlertas(
    filtros: List<Opcion>,
    elegido: String,
    cargando: Boolean,
    onElegir: (String) -> Unit,
) {
    Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        TituloLista("Alertas de cambio", cargando)
        Filtros(filtros, elegido, onElegir)
    }
}

@Composable
private fun TituloFuentes(estados: List<Opcion>, estado: MonitoreoUiState, viewModel: MonitoreoViewModel) {
    Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        TituloLista("Fuentes vigiladas", estado.cargandoFuentes)
        Text(
            "Estado de cada sitio oficial vigilado. Con «Chequear ahora» podés revisar uno en el momento; puede " +
                "tardar unos segundos.",
            style = estilo(12),
            color = EstuColores.Slate500,
        )
        BotonImportar(estado, viewModel::importar)
        Filtros(estados, estado.estadoFuentes, viewModel::elegirEstadoFuentes)
    }
}

@Composable
private fun TituloLista(texto: String, cargando: Boolean) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text(
            texto,
            style = estiloDisplay(18, FontWeight.Bold),
            color = EstuColores.Slate900,
            modifier = Modifier.semantics { heading() },
        )
        if (cargando) {
            CircularProgressIndicator(Modifier.size(18.dp), color = EstuColores.Brand600, strokeWidth = 2.dp)
        }
    }
}

@Composable
private fun Filtros(filtros: List<Opcion>, elegido: String, onElegir: (String) -> Unit) {
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        filtros.forEach { filtro ->
            ChipFiltro(
                texto = filtro.etiqueta,
                activo = filtro.valor == elegido,
                onClick = { onElegir(filtro.valor) },
            )
        }
    }
}

/** Crea las fuentes que falten a partir del sitio web de cada instituto. */
@Composable
private fun BotonImportar(estado: MonitoreoUiState, onImportar: () -> Unit) {
    BotonPanel(
        texto = "Importar sitios de institutos",
        icono = Icons.Outlined.FileDownload,
        variante = VarianteAccion.Ok,
        habilitado = estado.enviando == null,
        enviando = estado.enviando == PedidoImportar,
        onClick = onImportar,
    )
}

@Composable
private fun SinAlertas() {
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true) {
        Icon(
            Icons.Outlined.Celebration,
            contentDescription = null,
            tint = EstuColores.Emerald500,
            modifier = Modifier.size(24.dp).align(Alignment.CenterHorizontally),
        )
        TextoVacio("No hay alertas en esta lista. ¡Todo al día!")
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TarjetaAlerta(
    alerta: AlertaCambio,
    estado: MonitoreoUiState,
    onInstituto: () -> Unit,
    onUrl: () -> Unit,
    viewModel: MonitoreoViewModel,
) {
    TarjetaFicha(
        Modifier.fillMaxWidth().alpha(if (estado.cargando) 0.5f else 1f),
        bordeBlanco = true,
        relleno = 16.dp,
    ) {
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            val (fondoPrioridad, colorPrioridad) = coloresPrioridad(alerta.prioridad)
            Pildora(textoPrioridad(alerta), fondoPrioridad, colorPrioridad)
            val (fondoEstado, colorEstado) = coloresEstadoAlerta(alerta.estado)
            Pildora(alerta.estadoNombre, fondoEstado, colorEstado)
            Text(
                fechaHoraDosDigitos(alerta.detectadaEn),
                style = estilo(11, FontWeight.SemiBold),
                color = EstuColores.Slate500,
                modifier = Modifier.padding(vertical = 4.dp),
            )
        }
        Text(
            alerta.instituto,
            style = estilo(16, FontWeight.SemiBold),
            color = EstuColores.Slate900,
            modifier = Modifier
                .padding(top = 10.dp)
                .clickable(role = Role.Button, onClickLabel = "Ver la ficha del instituto", onClick = onInstituto),
        )
        EnlaceSitio(alerta.url, onUrl)
        if (alerta.lineas.isNotEmpty()) Extracto(alerta.lineas)
        if (alerta.motivoDescarte.isNotEmpty()) {
            Text(
                buildAnnotatedString {
                    withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append("Motivo del descarte:") }
                    append(" ${alerta.motivoDescarte}")
                },
                style = estilo(12),
                color = EstuColores.Slate500,
                modifier = Modifier.padding(top = 8.dp),
            )
        }
        alerta.cerradaPor?.let {
            Text(
                "Cerrada por $it",
                style = estilo(11),
                color = EstuColores.Slate500,
                modifier = Modifier.padding(top = 6.dp),
            )
        }
        if (alerta.abierta) Acciones(alerta.id, estado, viewModel)
    }
}

@Composable
private fun EnlaceSitio(url: String, onAbrir: () -> Unit) {
    Row(
        Modifier
            .clickable(role = Role.Button, onClickLabel = "Abrir el sitio", onClick = onAbrir)
            .heightIn(min = 40.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Icon(
            Icons.AutoMirrored.Outlined.OpenInNew,
            contentDescription = null,
            tint = EstuColores.Indigo600,
            modifier = Modifier.size(14.dp),
        )
        Text(url, style = estilo(12), color = EstuColores.Indigo600)
    }
}

@Composable
private fun SinFuentes(filtro: String, estado: MonitoreoUiState, onImportar: () -> Unit) {
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true) {
        Icon(
            Icons.Outlined.Radar,
            contentDescription = null,
            tint = EstuColores.Slate400,
            modifier = Modifier.size(24.dp).align(Alignment.CenterHorizontally),
        )
        if (filtro.isNotEmpty()) {
            TextoVacio("No hay sitios en este estado.")
        } else {
            TextoVacio("Todavía no hay sitios vigilados.")
            TextoVacio(
                "Importá los sitios web cargados en la ficha de cada instituto para empezar a recibir alertas.",
            )
            Row(Modifier.align(Alignment.CenterHorizontally).padding(top = 8.dp)) {
                BotonImportar(estado, onImportar)
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TarjetaFuente(
    fuente: FuenteMonitoreo,
    estado: MonitoreoUiState,
    onUrl: () -> Unit,
    onAlertas: () -> Unit,
    onChequear: () -> Unit,
) {
    val chequeando = estado.enviando == PedidoChequeo(fuente.id)
    TarjetaFicha(
        Modifier.fillMaxWidth().alpha(if (estado.cargandoFuentes) 0.5f else 1f),
        bordeBlanco = true,
        relleno = 16.dp,
    ) {
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            val (fondo, color) = coloresEstadoFuente(fuente.estado)
            Pildora(fuente.estadoNombre, fondo, color)
            if (fuente.alertasAbiertas > 0) {
                Pildora(
                    textoAlertasAbiertas(fuente.alertasAbiertas),
                    EstuColores.Indigo50,
                    EstuColores.Indigo600,
                    Modifier.clickable(role = Role.Button, onClickLabel = "Ver las alertas", onClick = onAlertas),
                )
            }
        }
        Text(
            fuente.instituto,
            style = estilo(14, FontWeight.SemiBold),
            color = EstuColores.Slate900,
            modifier = Modifier.padding(top = 10.dp),
        )
        EnlaceSitio(fuente.url, onUrl)
        Text(
            buildAnnotatedString {
                append(textoChequeos(fuente))
                textoFallos(fuente)?.let { fallos ->
                    append(" · ")
                    withStyle(SpanStyle(color = EstuColores.Rose600, fontWeight = FontWeight.SemiBold)) {
                        append(fallos)
                    }
                }
            },
            style = estilo(11),
            color = EstuColores.Slate500,
        )
        if (fuente.ultimoError.isNotEmpty()) {
            Text(
                recortar(fuente.ultimoError, LARGO_ERROR_FUENTE),
                style = estilo(11),
                color = EstuColores.Rose600,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
        if (fuente.sePuedeChequear) {
            Row(Modifier.padding(top = 12.dp)) {
                BotonPanel(
                    texto = if (chequeando) "Chequeando…" else "Chequear ahora",
                    icono = Icons.Outlined.Refresh,
                    variante = VarianteAccion.Neutro,
                    habilitado = estado.enviando == null,
                    enviando = chequeando,
                    onClick = onChequear,
                )
            }
        }
    }
}

/** Las líneas agregadas y quitadas; si son muchas, se deslizan dentro del recuadro. */
@Composable
private fun Extracto(lineas: List<LineaCambio>) {
    val forma = RoundedCornerShape(16.dp)
    Column(
        Modifier
            .padding(top = 4.dp)
            .fillMaxWidth()
            .background(EstuColores.Slate50, forma)
            .border(1.dp, EstuColores.Slate100, forma)
            .heightIn(max = 256.dp)
            .verticalScroll(rememberScrollState())
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        val codigo = estilo(12).copy(fontFamily = FontFamily.Monospace)
        lineas.forEach { linea ->
            when (linea.tipo) {
                "agregada" -> Text("+ ${linea.texto}", style = codigo, color = EstuColores.Emerald700)
                "quitada" -> Text(
                    buildAnnotatedString {
                        append("− ")
                        withStyle(SpanStyle(textDecoration = TextDecoration.LineThrough)) { append(linea.texto) }
                    },
                    style = codigo,
                    color = EstuColores.Rose700,
                )
                else -> Text(linea.texto, style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate500)
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Acciones(id: Int, estado: MonitoreoUiState, viewModel: MonitoreoViewModel) {
    val libre = estado.enviando == null
    FlowRow(
        Modifier.padding(top = 14.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        BotonPanel(
            texto = "Marcar revisada",
            icono = Icons.Outlined.Check,
            variante = VarianteAccion.Ok,
            habilitado = libre,
            enviando = estado.enviando == PedidoAlerta(id, AccionAlerta.Revisar),
            onClick = { viewModel.revisar(id) },
        )
        BotonPanel(
            texto = "Descartar",
            icono = Icons.Outlined.Close,
            variante = VarianteAccion.Neutro,
            habilitado = libre,
            onClick = { viewModel.alternarDescarte(id) },
        )
    }
    val descarte = estado.descartes[id]
    if (descarte != null) {
        CampoTexto(
            etiqueta = "Motivo del descarte",
            valor = descarte.motivo,
            onValor = { viewModel.escribirMotivo(id, it) },
            modifier = Modifier.padding(top = 12.dp, bottom = 10.dp),
            placeholder = "Ej.: cambió solo una noticia de la portada",
            error = descarte.error,
            habilitado = libre,
            lineas = 3,
        )
        BotonPanel(
            texto = "Confirmar descarte",
            variante = VarianteAccion.Peligro,
            habilitado = libre,
            enviando = estado.enviando == PedidoAlerta(id, AccionAlerta.Descartar),
            onClick = { viewModel.confirmarDescarte(id) },
        )
    }
}

private fun coloresPrioridad(prioridad: String): Pair<Color, Color> = when (prioridad) {
    "alta" -> EstuColores.Rose500 to Color.White
    "media" -> EstuColores.Amber50 to EstuColores.Amber700
    else -> EstuColores.Slate100 to EstuColores.Slate600
}

private fun coloresEstadoAlerta(estado: String): Pair<Color, Color> = when (estado) {
    "pendiente" -> EstuColores.Indigo50 to EstuColores.Indigo600
    "error_fuente" -> EstuColores.Rose50 to EstuColores.Rose700
    "revisada" -> EstuColores.Emerald50 to EstuColores.Emerald700
    else -> EstuColores.Slate100 to EstuColores.Slate600
}

private fun coloresEstadoFuente(estado: String): Pair<Color, Color> = when (estado) {
    "activo" -> EstuColores.Emerald50 to EstuColores.Emerald700
    "con_error" -> EstuColores.Rose50 to EstuColores.Rose700
    else -> EstuColores.Slate100 to EstuColores.Slate600
}
