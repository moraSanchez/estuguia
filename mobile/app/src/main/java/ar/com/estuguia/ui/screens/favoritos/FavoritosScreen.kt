package ar.com.estuguia.ui.screens.favoritos

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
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
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.EstadoLead
import ar.com.estuguia.data.model.Favorito
import ar.com.estuguia.data.model.Solicitud
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.DialogoConfirmar
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.FormaTarjeta
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.componentes.colorEstadoSolicitud
import ar.com.estuguia.ui.formato.fechaCorta
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter
import ar.com.estuguia.ui.theme.PlusJakartaSans

/** «Mis favoritos» (`web/cuenta/mis_favoritos.html`). */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FavoritosScreen(viewModel: FavoritosViewModel = viewModel(factory = FavoritosViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    val mensajero = LocalMensajero.current

    LaunchedEffect(viewModel) { viewModel.avisos.collect { mensajero.mostrar(it.texto, it.tipo) } }
    // Como la web, que muestra la lista al día cada vez que se abre.
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }

    val datos = estado.datos
    when {
        datos != null -> PullToRefreshBox(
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
                Column(
                    Modifier.padding(start = 16.dp, end = 16.dp, top = 40.dp, bottom = 40.dp),
                    verticalArrangement = Arrangement.spacedBy(24.dp),
                ) {
                    Encabezado()
                    Guardadas(datos.favoritos, estado.ocupado, navegacion, viewModel::quitar)
                    Solicitudes(datos.solicitudes, estado.ocupado, navegacion, viewModel::pedirRevocar)
                }
                PiePagina()
            }
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }

    if (estado.confirmarRevocar != null) {
        DialogoConfirmar(
            texto = CONFIRMAR_REVOCAR,
            onAceptar = viewModel::revocar,
            onCancelar = viewModel::cancelarRevocar,
        )
    }
}

internal fun estilo(tamanio: Int, peso: FontWeight = FontWeight.Normal, alto: Float = 1.5f) =
    TextStyle(fontFamily = Inter, fontWeight = peso, fontSize = tamanio.sp, lineHeight = (tamanio * alto).sp)

internal fun estiloDisplay(tamanio: Int, peso: FontWeight = FontWeight.ExtraBold) =
    TextStyle(fontFamily = PlusJakartaSans, fontWeight = peso, fontSize = tamanio.sp, lineHeight = (tamanio * 1.25f).sp)

@Composable
private fun Encabezado() {
    Column {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(Icons.Outlined.FavoriteBorder, null, tint = EstuColores.Rose500, modifier = Modifier.size(14.dp))
            Text(
                "TU LISTA",
                style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                color = EstuColores.Rose500,
            )
        }
        Text(
            "Mis favoritos",
            style = estiloDisplay(30).copy(letterSpacing = (-0.5).sp),
            color = EstuColores.Slate900,
            modifier = Modifier.padding(top = 8.dp),
        )
        Text(
            "Las carreras que guardaste y la información que pediste a los institutos. Podés quitar " +
                "una carrera o revocar un permiso cuando quieras.",
            style = estilo(14),
            color = EstuColores.Slate600,
            modifier = Modifier.padding(top = 8.dp),
        )
    }
}

/** Tarjeta blanca de sección (`rounded-3xl border-white shadow-xl`). */
@Composable
private fun Seccion(contenido: @Composable ColumnScope.() -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .shadow(16.dp, FormaTarjeta, spotColor = EstuColores.Indigo600.copy(alpha = 0.15f))
            .background(Color.White, FormaTarjeta)
            .border(1.dp, Color.White, FormaTarjeta),
        content = contenido,
    )
}

/** Botón píldora chico de las filas (`px-3.5 py-2 rounded-full text-xs`). */
@Composable
private fun BotonFila(
    texto: String,
    fondo: Color,
    colorTexto: Color,
    onClick: () -> Unit,
    borde: Color? = null,
    habilitado: Boolean = true,
    icono: (@Composable () -> Unit)? = null,
) {
    Surface(
        onClick = onClick,
        enabled = habilitado,
        shape = CircleShape,
        color = fondo,
        contentColor = colorTexto,
        modifier = Modifier
            .alpha(if (habilitado) 1f else 0.6f)
            .then(if (borde != null) Modifier.border(1.dp, borde, CircleShape) else Modifier),
    ) {
        Row(
            Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            icono?.invoke()
            Text(texto, style = estilo(12, FontWeight.SemiBold))
        }
    }
}

@Composable
private fun Guardadas(
    favoritos: List<Favorito>,
    ocupado: String?,
    navegacion: Navegacion,
    onQuitar: (Favorito) -> Unit,
) {
    Seccion {
        Text(
            "Carreras guardadas",
            style = estiloDisplay(18, FontWeight.Bold),
            color = EstuColores.Slate900,
            modifier = Modifier.padding(16.dp),
        )
        HorizontalDivider(color = EstuColores.Slate100)
        if (favoritos.isEmpty()) {
            Column(
                Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 48.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Icon(Icons.Outlined.FavoriteBorder, null, tint = EstuColores.Rose300, modifier = Modifier.size(24.dp))
                Text(
                    "Todavía no guardaste carreras. Tocá «Guardar» en la ficha de una carrera para tenerla a mano.",
                    style = estilo(14),
                    color = EstuColores.Slate500,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 8.dp, bottom = 16.dp),
                )
                BotonPrincipal(texto = "Buscar carreras", onClick = { navegacion.buscar() }, icono = null)
            }
        }
        favoritos.forEachIndexed { indice, favorito ->
            if (indice > 0) HorizontalDivider(color = EstuColores.Slate100)
            FilaFavorito(favorito, ocupado == claveFavorito(favorito), navegacion, onQuitar)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun FilaFavorito(favorito: Favorito, ocupado: Boolean, navegacion: Navegacion, onQuitar: (Favorito) -> Unit) {
    val carrera = favorito.carrera
    Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Column {
            Text(
                carrera.nombre,
                style = estilo(16, FontWeight.SemiBold),
                color = EstuColores.Slate900,
                modifier = if (carrera.publicada) {
                    Modifier.clickable { navegacion.fichaCarrera(carrera.id) }
                } else {
                    Modifier
                },
            )
            Text(
                carrera.instituto.nombre + (carrera.area?.let { " · ${it.nombre}" } ?: ""),
                style = estilo(12),
                color = EstuColores.Slate500,
            )
            Text(
                buildAnnotatedString {
                    append("Guardada el ${fechaCorta(favorito.fecha)}")
                    if (!carrera.publicada) {
                        append(" · ")
                        withStyle(SpanStyle(color = EstuColores.Amber700, fontWeight = FontWeight.SemiBold)) {
                            append("Ya no está publicada")
                        }
                    }
                },
                style = estilo(11),
                color = EstuColores.Slate400,
                modifier = Modifier.padding(top = 2.dp),
            )
        }
        if (carrera.publicada) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                BotonFila("Ver ficha", EstuColores.Indigo600, Color.White, { navegacion.fichaCarrera(carrera.id) })
                BotonFila(
                    "Quitar",
                    Color.White,
                    EstuColores.Slate600,
                    { onQuitar(favorito) },
                    borde = EstuColores.Slate200,
                    habilitado = !ocupado,
                )
            }
        }
    }
}

@Composable
private fun Solicitudes(
    solicitudes: List<Solicitud>,
    ocupado: String?,
    navegacion: Navegacion,
    onRevocar: (Solicitud) -> Unit,
) {
    Seccion {
        Column(Modifier.padding(16.dp)) {
            Text("Solicitudes de información", style = estiloDisplay(18, FontWeight.Bold), color = EstuColores.Slate900)
            Text(
                "Solo compartimos tu nombre y correo con el instituto al que se lo pediste. Si revocás " +
                    "el permiso, no los compartimos más por esa solicitud.",
                style = estilo(12),
                color = EstuColores.Slate500,
                modifier = Modifier.padding(top = 2.dp),
            )
        }
        HorizontalDivider(color = EstuColores.Slate100)
        if (solicitudes.isEmpty()) {
            Text(
                "No pediste información a ningún instituto.",
                style = estilo(14),
                color = EstuColores.Slate500,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 40.dp),
            )
        }
        solicitudes.forEachIndexed { indice, solicitud ->
            if (indice > 0) HorizontalDivider(color = EstuColores.Slate100)
            FilaSolicitud(solicitud, ocupado == claveSolicitud(solicitud), navegacion, onRevocar)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun FilaSolicitud(
    solicitud: Solicitud,
    ocupado: Boolean,
    navegacion: Navegacion,
    onRevocar: (Solicitud) -> Unit,
) {
    Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Column {
            Text(solicitud.carrera.nombre, style = estilo(16, FontWeight.SemiBold), color = EstuColores.Slate900)
            Text(solicitud.carrera.instituto.nombre, style = estilo(12), color = EstuColores.Slate500)
            Text(
                buildAnnotatedString {
                    append("Pedida el ${fechaCorta(solicitud.consentimientoEn)} · ")
                    withStyle(
                        SpanStyle(color = colorEstadoSolicitud(solicitud.estado), fontWeight = FontWeight.SemiBold),
                    ) { append(solicitud.estadoNombre) }
                    solicitud.revocadoEn?.let { append(" el ${fechaCorta(it)}") }
                },
                style = estilo(11),
                color = EstuColores.Slate400,
                modifier = Modifier.padding(top = 2.dp),
            )
        }
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            BotonFila(
                "Ver conversación",
                EstuColores.Indigo50,
                EstuColores.Indigo600,
                { navegacion.consulta(solicitud.id) },
                icono = { Icon(Icons.Outlined.ChatBubbleOutline, null, modifier = Modifier.size(14.dp)) },
            )
            if (solicitud.estado != EstadoLead.REVOCADO) {
                BotonFila(
                    "Revocar permiso",
                    EstuColores.Rose50,
                    EstuColores.Rose700,
                    { onRevocar(solicitud) },
                    borde = EstuColores.Rose200,
                    habilitado = !ocupado,
                )
            }
        }
    }
}
