package ar.com.estuguia.ui.screens.consultas

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.union
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.DoneAll
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.ConsultaDetalle
import ar.com.estuguia.data.model.Mensaje
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.DegradePrincipal
import ar.com.estuguia.ui.componentes.DialogoConfirmar
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.EstadoConsulta
import ar.com.estuguia.ui.componentes.FormaCaja
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.NoEncontrada
import ar.com.estuguia.ui.formato.fechaCorta
import ar.com.estuguia.ui.formato.fechaHora
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.screens.fichas.Carga
import ar.com.estuguia.ui.theme.EstuColores

/**
 * Hilo de una consulta (`mis_consultas.html` con `lead_actual`). En el
 * celular ocupa toda la pantalla: sin pestañas ni pie de página.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HiloScreen(viewModel: HiloViewModel = viewModel(factory = HiloViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    val mensajero = LocalMensajero.current

    LaunchedEffect(viewModel) { viewModel.avisos.collect { mensajero.mostrar(it.texto, it.tipo) } }
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }

    when (val carga = estado.carga) {
        Carga.Cargando -> CargandoPantalla()
        Carga.Error -> ErrorCarga(onReintentar = viewModel::cargar)
        Carga.NoEncontrada -> NoEncontrada("No encontramos esta consulta.", onVolver = { navegacion.buscar() })
        is Carga.Lista -> Hilo(carga.dato, estado, navegacion, viewModel)
    }

    if (estado.confirmarCerrar) {
        DialogoConfirmar(
            texto = CONFIRMAR_CERRAR,
            onAceptar = viewModel::cerrar,
            onCancelar = viewModel::cancelarCerrar,
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Hilo(consulta: ConsultaDetalle, estado: HiloUiState, navegacion: Navegacion, viewModel: HiloViewModel) {
    Column(Modifier.fillMaxSize().background(Color.White)) {
        Cabecera(consulta, estado.cerrando, navegacion, viewModel::pedirCerrar)
        HorizontalDivider(color = EstuColores.Slate100)

        val lista = rememberLazyListState()
        // Arranca mostrando el último mensaje (como `consultas.js`).
        val nota = notaDelInstituto(consulta)
        val ultimo = 1 + maxOf(consulta.mensajes.size, 1) + (if (nota != null) 1 else 0) - 1
        LaunchedEffect(consulta.mensajes.size, nota) { lista.scrollToItem(ultimo) }
        PullToRefreshBox(
            isRefreshing = estado.actualizando,
            onRefresh = { viewModel.actualizar(deslizando = true) },
            modifier = Modifier.weight(1f).fillMaxWidth().background(EstuColores.Slate50.copy(alpha = 0.7f)),
        ) {
            LazyColumn(
                state = lista,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                item {
                    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                        Text(
                            "Pediste información el ${fechaCorta(consulta.consentimientoEn)}. Compartimos tu " +
                                "nombre y correo con el instituto solo para esta consulta.",
                            style = estilo(11),
                            color = EstuColores.Slate500,
                            textAlign = TextAlign.Center,
                            modifier = Modifier
                                .widthIn(max = 448.dp)
                                .background(Color.White.copy(alpha = 0.8f), FormaCaja)
                                .border(1.dp, EstuColores.Slate100, FormaCaja)
                                .padding(horizontal = 12.dp, vertical = 8.dp),
                        )
                    }
                }
                if (consulta.mensajes.isEmpty()) {
                    item {
                        Column(
                            Modifier.fillMaxWidth().padding(vertical = 40.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                        ) {
                            Icon(
                                Icons.Outlined.ChatBubbleOutline,
                                null,
                                tint = EstuColores.Slate300,
                                modifier = Modifier.size(24.dp),
                            )
                            Text(
                                "Todavía no hay mensajes en esta conversación.",
                                style = estilo(14),
                                color = EstuColores.Slate500,
                                modifier = Modifier.padding(top = 8.dp),
                            )
                        }
                    }
                }
                items(consulta.mensajes, key = { it.id }) { mensaje ->
                    Burbuja(mensaje, consulta.carrera.instituto.nombre)
                }
                nota?.let { nota ->
                    item {
                        Text(
                            nota,
                            style = estilo(11),
                            color = EstuColores.Slate400,
                            textAlign = TextAlign.Center,
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                }
            }
        }

        HorizontalDivider(color = EstuColores.Slate100)
        Box(
            Modifier
                .fillMaxWidth()
                .background(Color.White)
                // Arriba del teclado o de la barra del sistema (la que sea más alta).
                .windowInsetsPadding(WindowInsets.navigationBars.union(WindowInsets.ime))
                .padding(start = 12.dp, end = 12.dp, top = 12.dp, bottom = 12.dp),
        ) {
            when (val pie = pieHilo(consulta)) {
                PieHilo.Caja -> CajaMensaje(
                    texto = estado.texto,
                    enviando = estado.enviando,
                    onTexto = viewModel::cambiarTexto,
                    onEnviar = viewModel::enviar,
                )
                is PieHilo.Revocado -> AvisoPie(Icons.Outlined.Lock, pie.texto, ambar = false)
                is PieHilo.Cerrado -> Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    AvisoPie(Icons.Outlined.DoneAll, pie.texto, ambar = false)
                    // La consulta nueva se pide en la ficha, con su consentimiento.
                    pie.carreraId?.let { id -> BotonVolverAConsultar { navegacion.fichaCarrera(id) } }
                }
                is PieHilo.SinEntregar -> AvisoPie(Icons.Outlined.Schedule, pie.texto, ambar = true)
            }
        }
    }
}

@Composable
private fun BotonVolverAConsultar(onClick: () -> Unit) {
    Box(
        Modifier
            .fillMaxWidth()
            .heightIn(min = 48.dp)
            .clip(CircleShape)
            .background(DegradePrincipal)
            .clickable(role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Text("Volver a consultar", style = estilo(14, FontWeight.SemiBold), color = Color.White)
    }
}

@Composable
private fun Cabecera(consulta: ConsultaDetalle, cerrando: Boolean, navegacion: Navegacion, onCerrar: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        IconButton(onClick = navegacion::volverAConsultas) {
            Icon(
                Icons.AutoMirrored.Outlined.ArrowBack,
                contentDescription = "Volver a mis consultas",
                tint = EstuColores.Slate600,
                modifier = Modifier.size(20.dp),
            )
        }
        Column(Modifier.weight(1f)) {
            Text(
                consulta.carrera.instituto.nombre,
                style = estiloDisplay(16, FontWeight.Bold),
                color = EstuColores.Slate900,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            val carrera = consulta.carrera
            Text(
                carrera.nombre,
                style = estilo(12),
                color = EstuColores.Slate500,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = if (carrera.publicada) {
                    Modifier.clickable { navegacion.fichaCarrera(carrera.id) }
                } else {
                    Modifier
                },
            )
        }
        EstadoConsulta(consulta.estado, consulta.estadoNombre)
        if (consulta.hiloAbierto) {
            Surface(
                onClick = onCerrar,
                enabled = !cerrando,
                shape = CircleShape,
                color = Color.White,
                contentColor = EstuColores.Slate600,
                modifier = Modifier
                    .size(36.dp)
                    .border(1.dp, EstuColores.Slate200, CircleShape)
                    .semantics { contentDescription = "Cerrar consulta" },
            ) {
                Box(contentAlignment = Alignment.Center) {
                    if (cerrando) {
                        CircularProgressIndicator(Modifier.size(14.dp), color = EstuColores.Slate600, strokeWidth = 2.dp)
                    } else {
                        Icon(Icons.Outlined.DoneAll, null, modifier = Modifier.size(16.dp))
                    }
                }
            }
        }
    }
}

/** `parciales/hilo_mensajes.html`: los propios a la derecha con degradé. */
@Composable
private fun Burbuja(mensaje: Mensaje, nombreOtro: String) {
    val propio = mensaje.propio
    val forma = if (propio) {
        RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp, bottomStart = 16.dp, bottomEnd = 6.dp)
    } else {
        RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp, bottomStart = 6.dp, bottomEnd = 16.dp)
    }
    Box(Modifier.fillMaxWidth(), contentAlignment = if (propio) Alignment.CenterEnd else Alignment.CenterStart) {
        Column(
            Modifier.fillMaxWidth(0.85f),
            horizontalAlignment = if (propio) Alignment.End else Alignment.Start,
        ) {
            // Los propios se reconocen por el lado y el color.
            if (!propio) {
                Text(
                    nombreOtro,
                    style = estilo(11, FontWeight.SemiBold),
                    color = EstuColores.Slate500,
                    modifier = Modifier.padding(horizontal = 4.dp).padding(bottom = 4.dp),
                )
            }
            Text(
                mensaje.cuerpo,
                style = estilo(14, alto = 1.625f),
                color = if (propio) Color.White else EstuColores.Slate800,
                modifier = Modifier
                    .shadow(1.dp, forma)
                    .then(
                        if (propio) {
                            Modifier.background(DegradePrincipal, forma)
                        } else {
                            Modifier.background(Color.White, forma).border(1.dp, EstuColores.Slate200, forma)
                        },
                    )
                    .padding(horizontal = 16.dp, vertical = 10.dp),
            )
            Row(
                Modifier.padding(horizontal = 4.dp).padding(top = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Text(fechaHora(mensaje.creadoEn), style = estilo(11), color = EstuColores.Slate400)
                if (propio) {
                    val leido = mensaje.leidoEn != null
                    Icon(
                        if (leido) Icons.Outlined.DoneAll else Icons.Outlined.Check,
                        contentDescription = if (leido) "Leído el ${fechaHora(mensaje.leidoEn)}" else "Enviado, sin leer",
                        tint = if (leido) EstuColores.Brand600 else EstuColores.Slate400,
                        modifier = Modifier.size(14.dp),
                    )
                }
            }
        }
    }
}

/**
 * `parciales/caja_mensaje.html`: crece con el texto hasta su alto máximo
 * y Enter hace salto de línea; se envía con el botón.
 */
@Composable
private fun CajaMensaje(texto: String, enviando: Boolean, onTexto: (String) -> Unit, onEnviar: () -> Unit) {
    val forma = RoundedCornerShape(16.dp)
    Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        BasicTextField(
            value = texto,
            onValueChange = onTexto,
            enabled = !enviando,
            textStyle = estilo(16).copy(color = EstuColores.Slate800),
            cursorBrush = SolidColor(EstuColores.Brand600),
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
            maxLines = 6,
            modifier = Modifier
                .weight(1f)
                .heightIn(min = 44.dp, max = 160.dp)
                .background(Color.White, forma)
                .border(1.dp, EstuColores.Slate200, forma)
                .padding(horizontal = 16.dp, vertical = 10.dp),
            decorationBox = { campo ->
                if (texto.isEmpty()) {
                    Text("Escribí tu mensaje al instituto…", style = estilo(16), color = EstuColores.Slate400)
                }
                campo()
            },
        )
        val activo = puedeEnviar(texto) && !enviando
        Box(
            Modifier
                .size(44.dp)
                .alpha(if (activo || enviando) 1f else 0.4f)
                .shadow(if (activo) 8.dp else 0.dp, CircleShape, spotColor = EstuColores.Brand600.copy(alpha = 0.5f))
                .background(DegradePrincipal, CircleShape)
                .clickable(enabled = activo, onClick = onEnviar)
                .semantics { contentDescription = "Enviar mensaje" },
            contentAlignment = Alignment.Center,
        ) {
            if (enviando) {
                CircularProgressIndicator(Modifier.size(18.dp), color = Color.White, strokeWidth = 2.dp)
            } else {
                Icon(Icons.AutoMirrored.Outlined.Send, null, tint = Color.White, modifier = Modifier.size(20.dp))
            }
        }
    }
}

@Composable
private fun AvisoPie(icono: ImageVector, texto: String, ambar: Boolean) {
    Row(
        Modifier
            .fillMaxWidth()
            .background(if (ambar) EstuColores.Amber50 else EstuColores.Slate50, FormaCaja)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(
            icono,
            null,
            tint = if (ambar) EstuColores.Amber800 else EstuColores.Slate400,
            modifier = Modifier.size(16.dp),
        )
        Text(texto, style = estilo(12), color = if (ambar) EstuColores.Amber800 else EstuColores.Slate600)
    }
}
