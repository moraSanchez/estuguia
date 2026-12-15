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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Celebration
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material.icons.outlined.Flag
import androidx.compose.material.icons.outlined.OutlinedFlag
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.DenunciaPendiente
import ar.com.estuguia.data.model.FiltroModeracion
import ar.com.estuguia.data.model.PublicacionModeracion
import ar.com.estuguia.data.model.RespuestaModeracion
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ChipFiltro
import ar.com.estuguia.ui.componentes.DegradePrincipal
import ar.com.estuguia.ui.componentes.DialogoConfirmar
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.Pildora
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstuColores
import kotlinx.coroutines.launch

/**
 * `/panel/moderacion/`: consultas, reseñas, respuestas y denuncias de la
 * comunidad, con los mismos filtros, textos y acciones que la web.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ModeracionScreen(
    onResumen: () -> Unit,
    irARespuestas: Boolean,
    viewModel: ModeracionViewModel = viewModel(factory = ModeracionViewModel.Factory),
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
    // Se abrió desde la tarjeta «Respuestas en moderación»: baja una sola vez.
    var faltaBajar by rememberSaveable { mutableStateOf(irARespuestas) }
    LaunchedEffect(datos != null) {
        if (datos != null && faltaBajar) {
            faltaBajar = false
            lista.scrollToItem(indiceRespuestas(datos))
        }
    }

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
                // Si cambia el orden, actualizar INDICE_PUBLICACIONES e indiceRespuestas.
                item(key = "encabezado") {
                    Column {
                        EncabezadoPanel(
                            titulo = "Moderación de la comunidad",
                            texto = "Revisá consultas, reseñas, respuestas y denuncias en menos de 72 h. Publicar o " +
                                "rechazar es inmediato; eliminar pide confirmación y borra también las respuestas y " +
                                "denuncias.",
                        )
                        PestanasPanel(
                            elegida = SeccionPanel.Moderacion,
                            porRevisar = datos.resumen.porRevisar,
                            onElegir = { if (it == SeccionPanel.Resumen) onResumen() },
                            modifier = Modifier.padding(top = 16.dp, bottom = 12.dp),
                        )
                    }
                }
                item(key = "tarjetas") {
                    GrillaTarjetas(tarjetasModeracion(datos.resumen)) { tipo ->
                        val filtro = filtroDe(tipo)
                        if (filtro != null) viewModel.elegirFiltro(filtro)
                        val destino = if (filtro != null) INDICE_PUBLICACIONES else indiceRespuestas(datos)
                        scope.launch { lista.animateScrollToItem(destino) }
                    }
                }
                item(key = "publicaciones") {
                    TituloPublicaciones(datos.filtros, estado.filtro, estado.cargando, viewModel::elegirFiltro)
                }
                if (datos.publicaciones.isEmpty()) {
                    item(key = "sin-publicaciones") { SinPublicaciones() }
                }
                items(datos.publicaciones, key = { "publicacion-${it.id}" }) { publicacion ->
                    TarjetaPublicacion(publicacion, estado, viewModel::moderar)
                }
                if (datos.paginas > 1) {
                    item(key = "paginas") {
                        Paginacion(datos.pagina, datos.paginas) { pagina ->
                            viewModel.irAPagina(pagina)
                            scope.launch { lista.scrollToItem(INDICE_PUBLICACIONES) }
                        }
                    }
                }
                item(key = "respuestas") { TituloSeccion("Respuestas en moderación") }
                if (datos.respuestas.isEmpty()) {
                    item(key = "sin-respuestas") {
                        TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true) {
                            TextoVacio("No hay respuestas esperando moderación.")
                        }
                    }
                }
                items(datos.respuestas, key = { "respuesta-${it.id}" }) { respuesta ->
                    TarjetaRespuesta(respuesta, estado, viewModel::moderar)
                }
            }
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }

    estado.porConfirmar?.let { pedido ->
        DialogoConfirmar(
            texto = textoConfirmacion(pedido).orEmpty(),
            onAceptar = viewModel::confirmar,
            onCancelar = viewModel::cancelar,
        )
    }
}

@Composable
private fun TituloSeccion(texto: String) {
    Text(
        texto,
        style = estiloDisplay(18, FontWeight.Bold),
        color = EstuColores.Slate900,
        modifier = Modifier.padding(top = 16.dp).semantics { heading() },
    )
}

@Composable
private fun TituloPublicaciones(
    filtros: List<FiltroModeracion>,
    elegido: String,
    cargando: Boolean,
    onElegir: (String) -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            TituloSeccion("Publicaciones")
            if (cargando) {
                CircularProgressIndicator(Modifier.size(18.dp), color = EstuColores.Brand600, strokeWidth = 2.dp)
            }
        }
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            filtros.forEach { filtro ->
                ChipFiltro(
                    texto = filtro.etiqueta + filtro.cantidad?.let { " $it" }.orEmpty(),
                    activo = filtro.valor == elegido,
                    onClick = { onElegir(filtro.valor) },
                )
            }
        }
    }
}

@Composable
private fun TextoVacio(texto: String) {
    Text(
        texto,
        style = estilo(14),
        color = EstuColores.Slate500,
        textAlign = TextAlign.Center,
        modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp),
    )
}

@Composable
private fun SinPublicaciones() {
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true) {
        Icon(
            Icons.Outlined.Celebration,
            contentDescription = null,
            tint = EstuColores.Emerald500,
            modifier = Modifier.size(24.dp).align(Alignment.CenterHorizontally),
        )
        TextoVacio("No hay publicaciones en esta lista. ¡Todo al día!")
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TarjetaPublicacion(
    publicacion: PublicacionModeracion,
    estado: ModeracionUiState,
    onModerar: (PedidoModeracion) -> Unit,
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
            val (fondo, color) = coloresEstado(publicacion.estado)
            Pildora(publicacion.estadoNombre, fondo, color)
            Pildora(textoTipo(publicacion), EstuColores.Indigo50, EstuColores.Indigo600)
            textoInstituto(publicacion)?.let { Pildora(it, EstuColores.Slate100, EstuColores.Slate600) }
            if (publicacion.denuncias.isNotEmpty()) {
                Pildora(textoDenuncias(publicacion.denuncias.size), EstuColores.Rose500, Color.White)
            }
        }
        Text(
            publicacion.titulo,
            style = estilo(16, FontWeight.SemiBold),
            color = EstuColores.Slate900,
            modifier = Modifier.padding(top = 10.dp),
        )
        Text(
            recortar(publicacion.texto, LARGO_TEXTO_PUBLICACION),
            style = estilo(14),
            color = EstuColores.Slate600,
            modifier = Modifier.padding(top = 6.dp),
        )
        Pie(pieDe(publicacion))
        if (publicacion.denuncias.isNotEmpty()) Denuncias(publicacion.denuncias)
        Botones(ObjetoModeracion.Publicacion, publicacion.id, accionesDe(publicacion), estado, onModerar)
    }
}

@Composable
private fun TarjetaRespuesta(
    respuesta: RespuestaModeracion,
    estado: ModeracionUiState,
    onModerar: (PedidoModeracion) -> Unit,
) {
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true, relleno = 16.dp) {
        Text(
            buildAnnotatedString {
                append("En respuesta a ")
                withStyle(SpanStyle(color = EstuColores.Slate700)) {
                    append("«${recortar(respuesta.publicacionTitulo, LARGO_TITULO_RESPUESTA)}»")
                }
            },
            style = estilo(12, FontWeight.SemiBold),
            color = EstuColores.Slate500,
        )
        Text(
            recortar(respuesta.texto, LARGO_TEXTO_RESPUESTA),
            style = estilo(14),
            color = EstuColores.Slate700,
            modifier = Modifier.padding(top = 6.dp),
        )
        Pie(pieDe(respuesta))
        Botones(ObjetoModeracion.Respuesta, respuesta.id, ACCIONES_RESPUESTA, estado, onModerar)
    }
}

@Composable
private fun Pie(texto: String) {
    Text(texto, style = estilo(12), color = EstuColores.Slate500, modifier = Modifier.padding(top = 8.dp))
}

@Composable
private fun Denuncias(denuncias: List<DenunciaPendiente>) {
    val forma = RoundedCornerShape(16.dp)
    Column(
        Modifier
            .padding(top = 10.dp)
            .fillMaxWidth()
            .background(EstuColores.Rose50, forma)
            .border(1.dp, EstuColores.Rose100, forma)
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        denuncias.forEach { denuncia ->
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(
                    Icons.Outlined.Flag,
                    contentDescription = null,
                    tint = EstuColores.Rose700,
                    modifier = Modifier.padding(top = 2.dp).size(14.dp),
                )
                Text(
                    "${motivoDe(denuncia)} · ${fechaDenuncia(denuncia)}",
                    style = estilo(12),
                    color = EstuColores.Rose700,
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Botones(
    objeto: ObjetoModeracion,
    id: Int,
    acciones: List<AccionModeracion>,
    estado: ModeracionUiState,
    onModerar: (PedidoModeracion) -> Unit,
) {
    FlowRow(
        Modifier.padding(top = 14.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        acciones.forEach { accion ->
            val pedido = PedidoModeracion(objeto, id, accion)
            BotonModerar(
                accion = accion,
                habilitado = estado.enviando == null,
                enviando = estado.enviando == pedido,
                onClick = { onModerar(pedido) },
            )
        }
    }
}

/** `parciales/boton_moderar.html`. */
@Composable
private fun BotonModerar(accion: AccionModeracion, habilitado: Boolean, enviando: Boolean, onClick: () -> Unit) {
    val fondo: Brush
    val borde: Color
    val color: Color
    when (accion.variante) {
        VarianteAccion.Ok -> {
            fondo = DegradePrincipal
            borde = Color.Transparent
            color = Color.White
        }
        VarianteAccion.Neutro -> {
            fondo = SolidColor(Color.White)
            borde = EstuColores.Slate200
            color = EstuColores.Slate600
        }
        VarianteAccion.Peligro -> {
            fondo = SolidColor(EstuColores.Rose50)
            borde = EstuColores.Rose200
            color = EstuColores.Rose700
        }
    }
    Row(
        Modifier
            .alpha(if (habilitado || enviando) 1f else 0.5f)
            .clip(CircleShape)
            .background(fondo, CircleShape)
            .border(1.dp, borde, CircleShape)
            .clickable(enabled = habilitado, role = Role.Button, onClick = onClick)
            .heightIn(min = 44.dp)
            .padding(horizontal = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (enviando) {
            CircularProgressIndicator(Modifier.size(16.dp), color = color, strokeWidth = 2.dp)
        } else {
            Icon(iconoDe(accion), contentDescription = null, tint = color, modifier = Modifier.size(16.dp))
        }
        Text(accion.etiqueta, style = estilo(13, FontWeight.SemiBold), color = color)
    }
}

@Composable
private fun Paginacion(pagina: Int, paginas: Int, onIr: (Int) -> Unit) {
    Row(
        Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (pagina > 1) ChipFiltro("← Anterior", activo = false, onClick = { onIr(pagina - 1) })
        Text("Página $pagina de $paginas", style = estilo(12), color = EstuColores.Slate500)
        if (pagina < paginas) ChipFiltro("Siguiente →", activo = false, onClick = { onIr(pagina + 1) })
    }
}

private fun coloresEstado(estado: String): Pair<Color, Color> = when (estado) {
    "publicada" -> EstuColores.Emerald50 to EstuColores.Emerald700
    "pendiente" -> EstuColores.Amber50 to EstuColores.Amber700
    "oculta" -> EstuColores.Rose50 to EstuColores.Rose700
    else -> EstuColores.Slate100 to EstuColores.Slate600
}

private fun iconoDe(accion: AccionModeracion): ImageVector = when (accion) {
    AccionModeracion.Publicar -> Icons.Outlined.Check
    AccionModeracion.Rechazar -> Icons.Outlined.Close
    AccionModeracion.Ocultar -> Icons.Outlined.VisibilityOff
    AccionModeracion.Desestimar -> Icons.Outlined.OutlinedFlag
    AccionModeracion.Eliminar -> Icons.Outlined.DeleteOutline
}
