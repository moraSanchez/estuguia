package ar.com.estuguia.ui.screens.consultas

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.api.UrlsWeb
import ar.com.estuguia.data.model.ConsultaLista
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.EstadoConsulta
import ar.com.estuguia.ui.componentes.FormaCaja
import ar.com.estuguia.ui.componentes.FormaTarjeta
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.formato.diaMesCorto
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.screens.fichas.Carga
import ar.com.estuguia.ui.theme.EstuColores

/** Listado de «Mis consultas» (`web/cuenta/mis_consultas.html` sin hilo abierto). */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ConsultasScreen(viewModel: ConsultasViewModel = viewModel(factory = ConsultasViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }

    when (val carga = estado.carga) {
        Carga.Cargando -> CargandoPantalla()
        Carga.Error, Carga.NoEncontrada -> {
            val falla = estado.falla
            if (falla?.sinPermiso == true) {
                BandejaEnLaWeb(falla.mensaje)
            } else {
                ErrorCarga(onReintentar = viewModel::cargar, mensaje = falla?.mensaje)
            }
        }
        is Carga.Lista -> PullToRefreshBox(
            isRefreshing = estado.actualizando,
            onRefresh = { viewModel.actualizar(deslizando = true) },
            modifier = Modifier.fillMaxSize(),
        ) {
            Column(
                Modifier
                    .fillMaxSize()
                    .background(EstuColores.Slate50)
                    .verticalScroll(rememberScrollState()),
            ) {
                Column(Modifier.padding(start = 16.dp, end = 16.dp, top = 32.dp, bottom = 40.dp)) {
                    Encabezado()
                    Listado(carga.dato, navegacion)
                }
                PiePagina()
            }
        }
    }
}

/** Cuentas de instituto: su bandeja está en el panel de la web. */
@Composable
private fun BandejaEnLaWeb(mensaje: String) {
    val uri = LocalUriHandler.current
    Column(
        Modifier.fillMaxSize().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Icon(Icons.Outlined.ChatBubbleOutline, null, tint = EstuColores.Brand600, modifier = Modifier.size(40.dp))
        Text(
            "Tu bandeja está en la web",
            style = estiloDisplay(20),
            color = EstuColores.Slate900,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 16.dp),
        )
        Text(
            mensaje,
            style = estilo(14),
            color = EstuColores.Slate500,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 6.dp, bottom = 20.dp),
        )
        BotonPrincipal(
            texto = "Abrir mi bandeja",
            onClick = { runCatching { uri.openUri(UrlsWeb.consultasDelInstituto()) } },
            icono = null,
        )
    }
}

@Composable
private fun Encabezado() {
    Column(Modifier.padding(bottom = 24.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(Icons.Outlined.ChatBubbleOutline, null, tint = EstuColores.Brand600, modifier = Modifier.size(14.dp))
            Text("BANDEJA", style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp), color = EstuColores.Brand600)
        }
        Text(
            "Mis consultas",
            style = estiloDisplay(30).copy(letterSpacing = (-0.5).sp),
            color = EstuColores.Slate900,
            modifier = Modifier.padding(top = 8.dp),
        )
        Text(
            "Tus conversaciones con los institutos a los que pediste información. Solo vos y el " +
                "instituto ven cada conversación.",
            style = estilo(14),
            color = EstuColores.Slate600,
            modifier = Modifier.padding(top = 8.dp),
        )
    }
}

@Composable
private fun Listado(consultas: List<ConsultaLista>, navegacion: Navegacion) {
    Column(
        Modifier
            .fillMaxWidth()
            .clip(FormaTarjeta)
            .background(Color.White, FormaTarjeta)
            .border(1.dp, EstuColores.Slate200, FormaTarjeta),
    ) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 14.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                "Conversaciones",
                style = estiloDisplay(14, FontWeight.Bold),
                color = EstuColores.Slate900,
                modifier = Modifier.weight(1f),
            )
            Text(consultas.size.toString(), style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate400)
        }
        HorizontalDivider(color = EstuColores.Slate100)
        if (consultas.isEmpty()) {
            Column(
                Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 48.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Icon(Icons.Outlined.ChatBubbleOutline, null, tint = EstuColores.Slate300, modifier = Modifier.size(24.dp))
                Text(
                    "Todavía no tenés consultas. Pedí información desde la ficha de una carrera de un " +
                        "instituto con convenio.",
                    style = estilo(14),
                    color = EstuColores.Slate500,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 8.dp, bottom = 16.dp),
                )
                BotonPrincipal(texto = "Buscar carreras", onClick = { navegacion.buscar() }, icono = null)
            }
        }
        consultas.forEachIndexed { indice, consulta ->
            if (indice > 0) HorizontalDivider(color = EstuColores.Slate100)
            FilaConsulta(consulta) { navegacion.consulta(consulta.id) }
        }
    }
}

@Composable
private fun FilaConsulta(consulta: ConsultaLista, onAbrir: () -> Unit) {
    val instituto = consulta.carrera.instituto.nombre
    Row(
        Modifier
            .fillMaxWidth()
            .clickable(onClick = onAbrir)
            .padding(horizontal = 16.dp, vertical = 14.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(
            Modifier.size(40.dp).background(EstuColores.Indigo50, FormaCaja),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                instituto.take(1).uppercase(),
                style = estiloDisplay(14),
                color = EstuColores.Indigo600,
            )
        }
        Column(Modifier.weight(1f)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    instituto,
                    style = estilo(14, if (consulta.sinLeer > 0) FontWeight.Bold else FontWeight.SemiBold),
                    color = EstuColores.Slate900,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                Text(diaMesCorto(consulta.ultimaActividad), style = estilo(11), color = EstuColores.Slate400)
            }
            Text(
                consulta.carrera.nombre,
                style = estilo(12),
                color = EstuColores.Slate500,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Row(
                Modifier.padding(top = 6.dp).fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                EstadoConsulta(consulta.estado, consulta.estadoNombre)
                if (consulta.sinLeer > 0) {
                    Box(
                        Modifier
                            .size(10.dp)
                            .background(EstuColores.Rose500, CircleShape)
                            .semantics { contentDescription = "${consulta.sinLeer} sin leer" },
                    )
                }
            }
        }
    }
}
