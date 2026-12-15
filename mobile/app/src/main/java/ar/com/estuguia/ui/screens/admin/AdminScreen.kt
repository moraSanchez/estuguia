package ar.com.estuguia.ui.screens.admin

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AccountBalance
import androidx.compose.material.icons.outlined.Dashboard
import androidx.compose.material.icons.outlined.EditNote
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Flag
import androidx.compose.material.icons.outlined.Handshake
import androidx.compose.material.icons.outlined.History
import androidx.compose.material.icons.outlined.HourglassEmpty
import androidx.compose.material.icons.outlined.Inbox
import androidx.compose.material.icons.outlined.NotificationsActive
import androidx.compose.material.icons.outlined.QuestionAnswer
import androidx.compose.material.icons.outlined.Radar
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material.icons.outlined.WifiOff
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.onPlaced
import androidx.compose.ui.layout.positionInParent
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.ResumenPanel
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.FormaCaja
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstuColores
import kotlin.math.roundToInt

/**
 * Portada del panel del equipo: las tarjetas de resumen de `/panel/` y
 * `/panel/moderacion/`. Solo la ve el equipo (`es_equipo`).
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdminScreen(
    onSeccion: (SeccionPanel) -> Unit,
    onCatalogo: (FiltrosCatalogo) -> Unit,
    onModeracion: (filtro: String, respuestas: Boolean) -> Unit,
    viewModel: AdminViewModel = viewModel(factory = AdminViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val mensajero = LocalMensajero.current
    LaunchedEffect(viewModel) {
        viewModel.avisos.collect { mensajero.mostrar(it.texto, it.tipo) }
    }
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }

    val resumen = estado.resumen
    when {
        resumen != null -> PullToRefreshBox(
            isRefreshing = estado.actualizando,
            onRefresh = viewModel::actualizar,
            modifier = Modifier.fillMaxSize().background(EstuColores.Slate50),
        ) {
            Contenido(resumen, onSeccion, onCatalogo, onModeracion)
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }
}

@Composable
private fun Contenido(
    resumen: ResumenPanel,
    onSeccion: (SeccionPanel) -> Unit,
    onCatalogo: (FiltrosCatalogo) -> Unit,
    onModeracion: (String, Boolean) -> Unit,
) {
    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(start = 16.dp, end = 16.dp, top = 32.dp, bottom = 40.dp),
    ) {
        EncabezadoPanel(
            titulo = "Resumen",
            texto = "Lo que está pendiente de revisión. Nada se publica sin que el equipo lo revise.",
        )
        PestanasPanel(
            elegida = SeccionPanel.Resumen,
            porRevisar = resumen.moderacion.porRevisar,
            alertas = resumen.alertas.abiertas,
            onElegir = onSeccion,
            modifier = Modifier.padding(top = 16.dp),
        )
        TituloGrupo("Revisión del catálogo")
        GrillaTarjetas(tarjetasCatalogo(resumen.catalogo, resumen.alertas)) { tipo ->
            val filtros = filtrosDe(tipo)
            if (filtros != null) onCatalogo(filtros) else onSeccion(SeccionPanel.Monitoreo)
        }
        ListasParaPublicar(resumen.catalogo.listasParaPublicar)
        TituloGrupo("Moderación de la comunidad")
        GrillaTarjetas(tarjetasModeracion(resumen.moderacion)) { tipo ->
            onModeracion(filtroDe(tipo) ?: FILTRO_MODERACION_INICIAL, tipo == TipoTarjeta.Respuestas)
        }
    }
}

@Composable
internal fun EncabezadoPanel(titulo: String, texto: String) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Icon(Icons.Outlined.Dashboard, null, tint = EstuColores.Indigo600, modifier = Modifier.size(14.dp))
        Text(
            "PANEL DE ADMINISTRACIÓN",
            style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
            color = EstuColores.Indigo600,
        )
    }
    Text(
        titulo,
        style = estiloDisplay(30).copy(letterSpacing = (-0.5).sp),
        color = EstuColores.Slate900,
        modifier = Modifier.padding(top = 8.dp).semantics { heading() },
    )
    Text(
        texto,
        style = estilo(14),
        color = EstuColores.Slate600,
        modifier = Modifier.padding(top = 8.dp),
    )
}

@Composable
private fun TituloGrupo(texto: String) {
    Text(
        texto,
        style = estiloDisplay(18, FontWeight.Bold),
        color = EstuColores.Slate900,
        modifier = Modifier.padding(top = 28.dp, bottom = 12.dp).semantics { heading() },
    )
}

/** Las secciones del panel (`parciales/panel_pestanas.html`), más el resumen. */
enum class SeccionPanel(val etiqueta: String, val icono: ImageVector) {
    Resumen("Resumen", Icons.Outlined.Dashboard),
    Catalogo("Catálogo", Icons.Outlined.School),
    Moderacion("Moderación", Icons.Outlined.VerifiedUser),
    Monitoreo("Monitoreo", Icons.Outlined.Radar),

    /** En la web están en el Django Admin. */
    Solicitudes("Solicitudes", Icons.Outlined.Inbox),
    Institutos("Institutos", Icons.Outlined.AccountBalance),
    Convenios("Convenios", Icons.Outlined.Handshake),
}

@Composable
internal fun PestanasPanel(
    elegida: SeccionPanel,
    porRevisar: Int,
    /** Alertas de cambio abiertas. */
    alertas: Int,
    onElegir: (SeccionPanel) -> Unit,
    modifier: Modifier = Modifier,
) {
    // No entran todas: se deslizan, y la elegida arranca a la vista.
    val desplazamiento = rememberScrollState()
    var inicioElegida by remember { mutableIntStateOf(0) }
    val margen = with(LocalDensity.current) { 56.dp.roundToPx() }
    LaunchedEffect(inicioElegida) { desplazamiento.scrollTo((inicioElegida - margen).coerceAtLeast(0)) }
    Row(
        modifier
            .clip(CircleShape)
            .background(Color.White, CircleShape)
            .border(1.dp, EstuColores.Slate200, CircleShape)
            .horizontalScroll(desplazamiento)
            .padding(4.dp),
    ) {
        SeccionPanel.entries.forEach { seccion ->
            val activa = seccion == elegida
            val color = if (activa) EstuColores.Indigo600 else EstuColores.Slate500
            Row(
                Modifier
                    .onPlaced { if (activa) inicioElegida = it.positionInParent().x.roundToInt() }
                    .clip(CircleShape)
                    .background(if (activa) EstuColores.Indigo50 else Color.Transparent)
                    .selectable(selected = activa, role = Role.Tab, onClick = { if (!activa) onElegir(seccion) })
                    .heightIn(min = 40.dp)
                    .padding(horizontal = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Icon(seccion.icono, null, tint = color, modifier = Modifier.size(16.dp))
                Text(seccion.etiqueta, style = estilo(14, FontWeight.SemiBold), color = color)
                val pendientes = when (seccion) {
                    SeccionPanel.Moderacion -> porRevisar
                    SeccionPanel.Monitoreo -> alertas
                    else -> 0
                }
                if (pendientes > 0) {
                    Text(
                        pendientes.toString(),
                        style = estilo(11, FontWeight.Bold),
                        color = Color.White,
                        modifier = Modifier
                            .background(EstuColores.Rose500, CircleShape)
                            .padding(horizontal = 7.dp, vertical = 1.dp)
                            .semantics { contentDescription = "$pendientes por revisar" },
                    )
                }
            }
        }
    }
}

/**
 * Dos tarjetas por fila, de la misma altura (`grid-cols-2`). Son enlaces,
 * como en la web, salvo las que `esEnlace` descarta.
 */
@Composable
internal fun GrillaTarjetas(
    tarjetas: List<TarjetaResumen>,
    esEnlace: (TipoTarjeta) -> Boolean = { true },
    onElegir: (TipoTarjeta) -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        tarjetas.chunked(2).forEach { fila ->
            Row(
                Modifier.fillMaxWidth().height(IntrinsicSize.Min),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                fila.forEach { tarjeta ->
                    val enlace = if (esEnlace(tarjeta.tipo)) {
                        Modifier.clickable(role = Role.Button) { onElegir(tarjeta.tipo) }
                    } else {
                        Modifier
                    }
                    Tarjeta(tarjeta, Modifier.weight(1f).fillMaxHeight().then(enlace))
                }
                if (fila.size == 1) Spacer(Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun Tarjeta(tarjeta: TarjetaResumen, modifier: Modifier = Modifier) {
    val aspecto = aspectoDe(tarjeta.tipo)
    // El lector de pantalla lee título, cantidad y nota de una sola vez.
    TarjetaFicha(modifier.semantics(mergeDescendants = true) { }, bordeBlanco = true, relleno = 16.dp) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                tarjeta.titulo,
                style = estilo(12, FontWeight.SemiBold),
                color = EstuColores.Slate500,
                modifier = Modifier.weight(1f),
            )
            Box(
                Modifier.size(36.dp).background(aspecto.fondo, FormaCaja),
                contentAlignment = Alignment.Center,
            ) {
                Icon(aspecto.icono, null, tint = aspecto.color, modifier = Modifier.size(18.dp))
            }
        }
        Text(
            tarjeta.valor ?: tarjeta.cantidad.toString(),
            style = estiloDisplay(if (tarjeta.valor == null) 28 else 20),
            color = EstuColores.Slate900,
            modifier = Modifier.padding(top = 8.dp),
        )
        tarjeta.nota?.let {
            Text(it, style = estilo(12), color = EstuColores.Slate500, modifier = Modifier.padding(top = 2.dp))
        }
        tarjeta.detalle?.let {
            Text(it, style = estilo(12), color = EstuColores.Slate500, modifier = Modifier.padding(top = 4.dp))
        }
    }
}

private class Aspecto(val icono: ImageVector, val fondo: Color, val color: Color)

private fun aspectoDe(tipo: TipoTarjeta): Aspecto = when (tipo) {
    TipoTarjeta.Borradores -> Aspecto(Icons.Outlined.EditNote, EstuColores.Amber50, EstuColores.Amber600)
    TipoTarjeta.Publicadas -> Aspecto(Icons.Outlined.Verified, EstuColores.Emerald50, EstuColores.Emerald600)
    TipoTarjeta.Incompletas -> Aspecto(Icons.Outlined.ErrorOutline, EstuColores.Rose50, EstuColores.Rose500)
    TipoTarjeta.Alertas -> Aspecto(Icons.Outlined.NotificationsActive, EstuColores.Indigo50, EstuColores.Indigo600)
    TipoTarjeta.Pendientes -> Aspecto(Icons.Outlined.HourglassEmpty, EstuColores.Amber50, EstuColores.Amber600)
    TipoTarjeta.Denunciadas -> Aspecto(Icons.Outlined.Flag, EstuColores.Rose50, EstuColores.Rose500)
    TipoTarjeta.Respuestas -> Aspecto(Icons.Outlined.QuestionAnswer, EstuColores.Indigo50, EstuColores.Indigo600)
    TipoTarjeta.Ocultas -> Aspecto(Icons.Outlined.VisibilityOff, EstuColores.Slate100, EstuColores.Slate500)
    TipoTarjeta.Fuentes -> Aspecto(Icons.Outlined.Radar, EstuColores.Emerald50, EstuColores.Emerald600)
    TipoTarjeta.FuentesConError -> Aspecto(Icons.Outlined.WifiOff, EstuColores.Rose50, EstuColores.Rose500)
    TipoTarjeta.Corrida -> Aspecto(Icons.Outlined.History, EstuColores.Amber50, EstuColores.Amber600)
}
