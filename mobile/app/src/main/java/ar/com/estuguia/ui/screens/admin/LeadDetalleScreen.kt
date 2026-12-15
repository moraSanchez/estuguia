package ar.com.estuguia.ui.screens.admin

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.EventoLead
import ar.com.estuguia.data.model.LeadDetalle
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.EstadoConsulta
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.formato.fechaCorta
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstuColores

/**
 * La auditoría de una solicitud, como su detalle en el Django Admin:
 * resumen, hitos e historial. Solo metadatos, nunca los mensajes.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LeadDetalleScreen(
    onCarrera: (Int) -> Unit,
    onInstituto: (Int) -> Unit,
    viewModel: LeadViewModel = viewModel(factory = LeadViewModel.Factory),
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

    val lead = estado.lead
    val bloqueo = estado.bloqueo
    when {
        lead != null -> PullToRefreshBox(
            isRefreshing = estado.actualizando,
            onRefresh = viewModel::actualizar,
            modifier = Modifier.fillMaxSize().background(EstuColores.Slate50),
        ) {
            Column(
                Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
                    .padding(start = 16.dp, end = 16.dp, top = 32.dp, bottom = 40.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text(
                    "Solicitud de información #${lead.id}",
                    style = estiloDisplay(24),
                    color = EstuColores.Slate900,
                    modifier = Modifier.semantics { heading() },
                )
                Persona(lead, onCarrera, onInstituto)
                Respuesta(lead)
                Hitos(hitosDe(lead))
                Historial(lead.eventos)
            }
        }
        bloqueo != null -> Box(
            Modifier.fillMaxSize().background(EstuColores.Slate50).padding(24.dp),
            contentAlignment = Alignment.Center,
        ) {
            TextoVacio(bloqueo)
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }
}

@Composable
private fun Persona(lead: LeadDetalle, onCarrera: (Int) -> Unit, onInstituto: (Int) -> Unit) {
    val uri = LocalUriHandler.current
    val contexto = LocalContext.current
    val mensajero = LocalMensajero.current
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true, relleno = 16.dp) {
        Etiqueta("Estudiante")
        val email = lead.email
        if (email == null) {
            Text(DATOS_OCULTOS, style = estiloDisplay(20, FontWeight.Bold), color = EstuColores.Slate900)
            Text(
                NOTA_DATOS_OCULTOS,
                style = estilo(13),
                color = EstuColores.Slate500,
                modifier = Modifier.padding(top = 4.dp),
            )
        } else {
            Text(
                lead.estudiante.orEmpty(),
                style = estiloDisplay(20, FontWeight.Bold),
                color = EstuColores.Slate900,
            )
            Text(
                email,
                style = estilo(14),
                color = EstuColores.Indigo600,
                modifier = Modifier
                    .clickable(role = Role.Button, onClickLabel = "Escribir un correo") {
                        runCatching { uri.openUri("mailto:$email") }
                            .onFailure { mensajero.mostrar("No se pudo abrir el correo.", TipoMensaje.Error) }
                    }
                    .padding(vertical = 8.dp),
            )
            BotonPanel(
                texto = "Copiar",
                icono = Icons.Outlined.ContentCopy,
                variante = VarianteAccion.Neutro,
                onClick = {
                    val portapapeles = contexto.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    portapapeles.setPrimaryClip(ClipData.newPlainText("Correo", email))
                    mensajero.mostrar("Copiado", TipoMensaje.Exito)
                },
            )
        }
        Enlace("Carrera", lead.carrera) { onCarrera(lead.carreraId) }
        Enlace("Instituto", lead.instituto) { onInstituto(lead.institutoId) }
    }
}

@Composable
private fun Enlace(tipo: String, nombre: String, onClick: () -> Unit) {
    Column(
        Modifier
            .padding(top = 10.dp)
            .fillMaxWidth()
            .clickable(role = Role.Button, onClickLabel = "Abrir", onClick = onClick)
            .heightIn(min = 44.dp),
    ) {
        Etiqueta(tipo)
        Text(nombre, style = estilo(14, FontWeight.SemiBold), color = EstuColores.Indigo600)
    }
}

@Composable
private fun Respuesta(lead: LeadDetalle) {
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true, relleno = 16.dp) {
        EstadoConsulta(lead.estado, lead.estadoNombre)
        Column(Modifier.padding(top = 12.dp)) {
            Etiqueta("Primera respuesta")
            Text(
                lead.primeraRespuesta ?: "Sin responder",
                style = estiloDisplay(20),
                color = if (lead.primeraRespuesta == null) EstuColores.Slate500 else EstuColores.Slate900,
            )
            Text(textoMensajes(lead), style = estilo(12), color = EstuColores.Slate500)
        }
    }
}

/** Dos por fila, de la misma altura. */
@Composable
private fun Hitos(hitos: List<HitoLead>) {
    hitos.chunked(2).forEach { fila ->
        Row(
            Modifier.fillMaxWidth().height(IntrinsicSize.Min),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            fila.forEach { hito -> Hito(hito, Modifier.weight(1f).fillMaxHeight()) }
        }
    }
}

@Composable
private fun Hito(hito: HitoLead, modifier: Modifier) {
    val color = when (hito.tono) {
        TonoHito.Ok -> EstuColores.Emerald600
        TonoHito.Pendiente -> EstuColores.Amber600
        TonoHito.Neutro -> EstuColores.Slate400
        TonoHito.Alerta -> EstuColores.Rose500
    }
    TarjetaFicha(modifier.semantics(mergeDescendants = true) { }, bordeBlanco = true, relleno = 16.dp) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Box(Modifier.size(8.dp).background(color, CircleShape))
            Text(hito.titulo, style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate500)
        }
        Text(
            hito.valor,
            style = estiloDisplay(16, FontWeight.Bold),
            color = if (hito.tono == TonoHito.Alerta) EstuColores.Rose700 else EstuColores.Slate900,
            modifier = Modifier.padding(top = 6.dp),
        )
        Text(hito.nota, style = estilo(12), color = EstuColores.Slate500, modifier = Modifier.padding(top = 2.dp))
    }
}

@Composable
private fun Historial(eventos: List<EventoLead>) {
    TarjetaFicha(Modifier.fillMaxWidth(), bordeBlanco = true, relleno = 16.dp) {
        Text(
            "Historial de actividad",
            style = estiloDisplay(18, FontWeight.Bold),
            color = EstuColores.Slate900,
            modifier = Modifier.semantics { heading() },
        )
        Text(
            "Solo metadatos: el contenido de los mensajes es privado",
            style = estilo(12),
            color = EstuColores.Slate500,
            modifier = Modifier.padding(top = 2.dp),
        )
        eventos.forEach { evento -> Evento(evento) }
    }
}

@Composable
private fun Evento(evento: EventoLead) {
    val alerta = evento.tipo == "alerta"
    val colorActor = if (evento.actor == "instituto") EstuColores.Emerald600 else EstuColores.Indigo600
    Row(
        Modifier
            .padding(top = 12.dp)
            .fillMaxWidth()
            .background(if (alerta) EstuColores.Rose50 else Color.Transparent, RoundedCornerShape(12.dp))
            .padding(if (alerta) 10.dp else 0.dp)
            .semantics(mergeDescendants = true) { },
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box(Modifier.padding(top = 6.dp).size(8.dp).background(colorActor, CircleShape))
        Column(Modifier.weight(1f)) {
            Text(
                "${fechaCorta(evento.fecha)} ${hora(evento.fecha)}",
                style = estilo(12),
                color = EstuColores.Slate500,
            )
            Text(
                evento.accion,
                style = estilo(14, FontWeight.SemiBold),
                color = if (alerta) EstuColores.Rose700 else EstuColores.Slate900,
            )
            Text(
                (listOf(nombreActor(evento.actor)) + evento.detalles).joinToString(" · "),
                style = estilo(12),
                color = EstuColores.Slate600,
            )
        }
    }
}

@Composable
private fun Etiqueta(texto: String) {
    Text(texto, style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate500)
}
