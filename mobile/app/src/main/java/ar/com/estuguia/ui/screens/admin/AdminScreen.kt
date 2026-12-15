package ar.com.estuguia.ui.screens.admin

import androidx.compose.foundation.background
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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Dashboard
import androidx.compose.material.icons.outlined.EditNote
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Flag
import androidx.compose.material.icons.outlined.HourglassEmpty
import androidx.compose.material.icons.outlined.NotificationsActive
import androidx.compose.material.icons.outlined.QuestionAnswer
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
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

/**
 * Portada del panel del equipo: las tarjetas de resumen de `/panel/` y
 * `/panel/moderacion/`. Solo la ve el equipo (`es_equipo`).
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdminScreen(viewModel: AdminViewModel = viewModel(factory = AdminViewModel.Factory)) {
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
            Contenido(resumen)
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }
}

@Composable
private fun Contenido(resumen: ResumenPanel) {
    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(start = 16.dp, end = 16.dp, top = 32.dp, bottom = 40.dp),
    ) {
        Encabezado()
        TituloGrupo("Revisión del catálogo")
        Grilla(tarjetasCatalogo(resumen))
        textoListasParaPublicar(resumen.catalogo.listasParaPublicar)?.let { texto ->
            Row(
                Modifier.padding(top = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Box(Modifier.size(8.dp).background(EstuColores.Emerald500, CircleShape))
                Text(texto, style = estilo(13, FontWeight.Medium), color = EstuColores.Slate600)
            }
        }
        TituloGrupo("Moderación de la comunidad")
        Grilla(tarjetasModeracion(resumen))
    }
}

@Composable
private fun Encabezado() {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Icon(Icons.Outlined.Dashboard, null, tint = EstuColores.Indigo600, modifier = Modifier.size(14.dp))
        Text(
            "PANEL DE ADMINISTRACIÓN",
            style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
            color = EstuColores.Indigo600,
        )
    }
    Text(
        "Resumen",
        style = estiloDisplay(30).copy(letterSpacing = (-0.5).sp),
        color = EstuColores.Slate900,
        modifier = Modifier.padding(top = 8.dp).semantics { heading() },
    )
    Text(
        "Lo que está pendiente de revisión. Nada se publica sin que el equipo lo revise.",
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

/** Dos tarjetas por fila, de la misma altura (`grid-cols-2`). */
@Composable
private fun Grilla(tarjetas: List<TarjetaResumen>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        tarjetas.chunked(2).forEach { fila ->
            Row(
                Modifier.fillMaxWidth().height(IntrinsicSize.Min),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                fila.forEach { Tarjeta(it, Modifier.weight(1f).fillMaxHeight()) }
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
            tarjeta.cantidad.toString(),
            style = estiloDisplay(28),
            color = EstuColores.Slate900,
            modifier = Modifier.padding(top = 8.dp),
        )
        tarjeta.nota?.let {
            Text(it, style = estilo(12), color = EstuColores.Slate500, modifier = Modifier.padding(top = 2.dp))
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
}
