package ar.com.estuguia.ui.screens.comunidad

import android.graphics.Bitmap
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material.icons.automirrored.outlined.Login
import androidx.compose.material.icons.filled.Star
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.AddComment
import androidx.compose.material.icons.outlined.ArrowUpward
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.Flag
import androidx.compose.material.icons.outlined.Forum
import androidx.compose.material.icons.outlined.Paid
import androidx.compose.material.icons.outlined.Public
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.InstitutoResena
import ar.com.estuguia.data.model.Publicacion
import ar.com.estuguia.data.model.RespuestaComunidad
import ar.com.estuguia.ui.componentes.AvatarUsuario
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ChipFiltro
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.componentes.SelectorPildora
import ar.com.estuguia.ui.componentes.coloresCampo
import ar.com.estuguia.ui.componentes.fondoCielo
import ar.com.estuguia.ui.formato.tiempoDesde
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstuColores

/** «Comunidad» (`web/comunidad.html`, decisión 04). */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ComunidadScreen(viewModel: ComunidadViewModel = viewModel(factory = ComunidadViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    val mensajero = LocalMensajero.current
    val scroll = rememberScrollState()

    LaunchedEffect(viewModel) { viewModel.avisos.collect { mensajero.mostrar(it.texto, it.tipo) } }
    // Al cambiar de página o de filtro se vuelve arriba, como al recargar la web.
    LaunchedEffect(estado.pagina, estado.filtros) { if (scroll.value > 0) scroll.scrollTo(0) }

    val publicaciones = estado.publicaciones
    when {
        publicaciones != null -> PullToRefreshBox(
            isRefreshing = estado.actualizando,
            onRefresh = viewModel::actualizar,
            modifier = Modifier.fillMaxSize(),
        ) {
            Column(
                Modifier
                    .fillMaxSize()
                    .background(EstuColores.Slate50)
                    .verticalScroll(scroll),
            ) {
                Encabezado(
                    logueada = navegacion.logueada,
                    onCrear = viewModel::abrirFormulario,
                    onIngresar = navegacion::ingresar,
                )
                Column(
                    Modifier.padding(start = 16.dp, end = 16.dp, top = 32.dp, bottom = 40.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp),
                ) {
                    Buscador(estado, viewModel)
                    if (estado.cargando) {
                        Box(Modifier.fillMaxWidth().padding(vertical = 32.dp), contentAlignment = Alignment.Center) {
                            CircularProgressIndicator(Modifier.size(28.dp), color = EstuColores.Brand600, strokeWidth = 2.dp)
                        }
                    } else if (publicaciones.isEmpty()) {
                        SinPublicaciones(navegacion.logueada, viewModel::abrirFormulario)
                    } else {
                        publicaciones.forEach { publicacion ->
                            TarjetaPublicacion(
                                publicacion = publicacion,
                                estado = estado,
                                navegacion = navegacion,
                                viewModel = viewModel,
                            )
                        }
                    }
                    if (!estado.cargando && estado.paginas > 1) {
                        Paginacion(estado.pagina, estado.paginas, viewModel::irAPagina)
                    }
                    Spacer(Modifier.height(8.dp))
                    Normas()
                    estado.opciones?.temasPopulares?.takeIf { it.isNotEmpty() }?.let { temas ->
                        TemasPopulares(temas, viewModel::buscarTema)
                    }
                    TarjetaTest(navegacion::test)
                }
                PiePagina()
            }
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }

    if (estado.formularioAbierto && navegacion.logueada) {
        val hoja = rememberModalBottomSheetState(skipPartiallyExpanded = true)
        ModalBottomSheet(
            onDismissRequest = viewModel::cerrarFormulario,
            sheetState = hoja,
            containerColor = Color.White,
            shape = RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp),
        ) {
            FormularioPublicar(estado, viewModel)
        }
    }
}

private val FormaTarjeta = RoundedCornerShape(24.dp)

/** `bg-white rounded-3xl border border-slate-100 shadow-sm`. */
@Composable
private fun Tarjeta(modifier: Modifier = Modifier, relleno: Int = 20, contenido: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier
            .fillMaxWidth()
            .shadow(1.dp, FormaTarjeta)
            .background(Color.White, FormaTarjeta)
            .border(1.dp, EstuColores.Slate100, FormaTarjeta)
            .clip(FormaTarjeta)
            .padding(relleno.dp),
        content = contenido,
    )
}

// ---------------------------------------------------------------------
// Encabezado
// ---------------------------------------------------------------------

@Composable
private fun Encabezado(logueada: Boolean, onCrear: () -> Unit, onIngresar: () -> Unit) {
    Column(
        Modifier.fillMaxWidth().fondoCielo().padding(start = 16.dp, end = 16.dp, top = 40.dp, bottom = 48.dp),
        verticalArrangement = Arrangement.spacedBy(24.dp),
    ) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Icon(Icons.Outlined.Forum, null, tint = EstuColores.Indigo600, modifier = Modifier.size(14.dp))
                Text(
                    "COMUNIDAD ESTUGUÍA",
                    style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                    color = EstuColores.Indigo600,
                )
            }
            Text(
                "Preguntale a quienes ya cursan",
                style = estiloDisplay(30).copy(letterSpacing = (-0.5).sp),
                color = EstuColores.Slate900,
                modifier = Modifier.padding(top = 8.dp),
            )
            Text(
                "Consultas sobre cursada, salida laboral e inscripción, y reseñas de estudiantes, egresados y " +
                    "aspirantes de institutos terciarios.",
                style = estilo(14),
                color = EstuColores.Slate600,
                modifier = Modifier.padding(top = 8.dp),
            )
        }
        if (logueada) {
            BotonPrincipal("Crear consulta", onClick = onCrear, icono = Icons.Outlined.Add, modifier = Modifier.fillMaxWidth())
        } else {
            BotonPrincipal(
                "Ingresá para participar",
                onClick = onIngresar,
                icono = Icons.AutoMirrored.Outlined.Login,
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}

// ---------------------------------------------------------------------
// Buscador, categorías y orden
// ---------------------------------------------------------------------

@Composable
private fun Buscador(estado: ComunidadUiState, viewModel: ComunidadViewModel) {
    Tarjeta(relleno = 12) {
        OutlinedTextField(
            value = estado.textoBuscador,
            onValueChange = viewModel::cambiarBuscador,
            placeholder = { Text("Buscar consultas o reseñas…", style = estilo(14), color = EstuColores.Slate400) },
            leadingIcon = { Icon(Icons.Outlined.Search, null, tint = EstuColores.Slate400, modifier = Modifier.size(16.dp)) },
            singleLine = true,
            textStyle = estilo(14),
            shape = CircleShape,
            colors = coloresCampo(),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { viewModel.buscar() }),
            modifier = Modifier.fillMaxWidth().semantics { contentDescription = "Buscar en la comunidad" },
        )
        Spacer(Modifier.height(12.dp))
        val opciones = estado.opciones
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(
                Modifier.weight(1f).horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                opciones?.categorias?.forEach { categoria ->
                    ChipFiltro(
                        texto = categoria.etiqueta,
                        activo = categoria.valor == estado.filtros.categoria,
                        onClick = { viewModel.elegirCategoria(categoria.valor) },
                    )
                }
            }
            if (opciones != null) {
                SelectorPildora(
                    opciones = opciones.ordenes.map { it.valor to it.etiqueta },
                    elegida = estado.filtros.orden,
                    descripcion = "Ordenar",
                    onElegir = viewModel::elegirOrden,
                )
            }
        }
    }
}

// ---------------------------------------------------------------------
// Publicación
// ---------------------------------------------------------------------

@Composable
private fun TarjetaPublicacion(
    publicacion: Publicacion,
    estado: ComunidadUiState,
    navegacion: Navegacion,
    viewModel: ComunidadViewModel,
) {
    val ocupada = estado.ocupada == publicacion.id
    var denunciando by rememberSaveable(publicacion.id) { mutableStateOf(false) }
    if (denunciando) {
        DialogoDenunciar(
            titulo = publicacion.titulo,
            onDenunciar = { motivo ->
                denunciando = false
                viewModel.denunciar(publicacion, motivo)
            },
            onCancelar = { denunciando = false },
        )
    }
    Tarjeta {
        // Cabecera, título y texto a todo el ancho, sin columna lateral.
        Column(Modifier.fillMaxWidth()) {
            Metadatos(publicacion, viewModel::fotoAutor)
            Text(
                publicacion.titulo,
                style = estiloDisplay(16, FontWeight.Bold).copy(lineHeight = 22.sp),
                color = EstuColores.Slate900,
                modifier = Modifier.padding(top = 6.dp),
            )
            if (publicacion.esResena) {
                Row(
                    Modifier.padding(top = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Estrellas(publicacion.puntaje ?: 0)
                    publicacion.instituto?.let {
                        Text(it.nombre, style = estilo(12), color = EstuColores.Slate500, maxLines = 2)
                    }
                }
            }
            Text(
                publicacion.texto,
                style = estilo(14, alto = 1.625f),
                color = EstuColores.Slate600,
                modifier = Modifier.padding(top = 8.dp),
            )
            // El voto va en una pastilla junto a «N respuestas», sobre la lista.
            Respuestas(
                publicacion = publicacion,
                estado = estado,
                navegacion = navegacion,
                viewModel = viewModel,
                onVotar = { if (navegacion.logueada) viewModel.votar(publicacion) else navegacion.ingresar() },
                votoHabilitado = !ocupada,
            )
            if (puedeDenunciar(publicacion, navegacion.logueada)) {
                Row(
                    Modifier
                        .padding(top = 8.dp)
                        .clip(RoundedCornerShape(8.dp))
                        .clickable(enabled = !ocupada) { denunciando = true }
                        .padding(vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Icon(Icons.Outlined.Flag, null, tint = EstuColores.Slate400, modifier = Modifier.size(14.dp))
                    Text("Denunciar", style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate400)
                }
            }
        }
    }
}

/** Pastilla «↑ N»: votar como útil, junto al contador de respuestas. */
@Composable
private fun BotonVoto(publicacion: Publicacion, habilitado: Boolean, onVotar: () -> Unit) {
    val votada = publicacion.votada
    val interactiva = puedeInteractuar(publicacion)
    val borde = when {
        !interactiva -> EstuColores.Slate100
        votada -> EstuColores.Indigo100
        else -> EstuColores.Slate200
    }
    val flecha = when {
        !interactiva -> EstuColores.Slate300
        votada -> EstuColores.Indigo600
        else -> EstuColores.Slate400
    }
    Row(
        Modifier
            .clip(CircleShape)
            .background(if (votada && interactiva) EstuColores.Indigo50 else Color.White, CircleShape)
            .border(1.dp, borde, CircleShape)
            .then(
                if (interactiva) {
                    Modifier
                        .clickable(enabled = habilitado, role = Role.Button, onClick = onVotar)
                        .semantics {
                            contentDescription = "Votar como útil, ${publicacion.cantidadVotos} votos"
                            stateDescription = if (votada) "Votada" else "Sin votar"
                        }
                } else {
                    Modifier
                },
            )
            .padding(horizontal = 12.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Icon(Icons.Outlined.ArrowUpward, null, tint = flecha, modifier = Modifier.size(16.dp))
        Text(
            publicacion.cantidadVotos.toString(),
            style = estilo(13, FontWeight.Bold),
            color = if (votada) EstuColores.Indigo600 else EstuColores.Slate700,
        )
    }
}

@Composable
private fun Metadatos(publicacion: Publicacion, cargarFoto: suspend (String) -> Bitmap?) {
    FlowRow(
        horizontalArrangement = Arrangement.spacedBy(6.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
        itemVerticalAlignment = Alignment.CenterVertically,
    ) {
        AvatarAutor(publicacion.autorFoto, publicacion.autor, cargarFoto)
        if (publicacion.esResena) {
            Pastilla("Reseña", EstuColores.Amber50, EstuColores.Amber700)
        } else {
            Pastilla(publicacion.categoriaNombre, EstuColores.Brand50, EstuColores.Brand700)
        }
        if (publicacion.estado == Publicacion.ESTADO_PENDIENTE) {
            Pastilla("En moderación", EstuColores.Slate100, EstuColores.Slate600)
        }
        Text(publicacion.autor, style = estilo(11, FontWeight.SemiBold), color = EstuColores.Slate700)
        Text("· ${publicacion.relacionNombre}", style = estilo(11), color = EstuColores.Slate400)
        Text("· hace ${tiempoDesde(publicacion.creadaEn)}", style = estilo(11), color = EstuColores.Slate400)
    }
}

@Composable
private fun Pastilla(texto: String, fondo: Color, color: Color) {
    Text(
        texto,
        style = estilo(11, FontWeight.SemiBold),
        color = color,
        modifier = Modifier.background(fondo, CircleShape).padding(horizontal = 8.dp, vertical = 2.dp),
    )
}

@Composable
private fun Estrellas(puntaje: Int) {
    Row(Modifier.semantics { contentDescription = "$puntaje de 5 estrellas" }) {
        (1..5).forEach { numero ->
            Icon(
                Icons.Filled.Star,
                null,
                tint = if (numero <= puntaje) EstuColores.Amber500 else EstuColores.Slate300,
                modifier = Modifier.size(14.dp),
            )
        }
    }
}

@Composable
private fun Respuestas(
    publicacion: Publicacion,
    estado: ComunidadUiState,
    navegacion: Navegacion,
    viewModel: ComunidadViewModel,
    onVotar: () -> Unit,
    votoHabilitado: Boolean,
) {
    val abierta = publicacion.id in estado.abiertas
    Row(
        Modifier.padding(top = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        BotonVoto(publicacion, habilitado = votoHabilitado, onVotar = onVotar)
        Row(
            Modifier
                .clip(RoundedCornerShape(8.dp))
                .clickable { viewModel.alternarRespuestas(publicacion.id) }
                .padding(horizontal = 4.dp, vertical = 6.dp)
                .semantics { stateDescription = if (abierta) "Desplegadas" else "Plegadas" },
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Icon(Icons.Outlined.ChatBubbleOutline, null, tint = EstuColores.Slate500, modifier = Modifier.size(16.dp))
            Text(textoRespuestas(publicacion.respuestas.size), style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate500)
        }
    }
    AnimatedVisibility(abierta) {
        // `border-l-2 border-indigoSoft-100 pl-3`, a todo el ancho de la tarjeta.
        Row(Modifier.fillMaxWidth().padding(top = 12.dp).height(IntrinsicSize.Min)) {
            Box(Modifier.width(2.dp).fillMaxHeight().background(EstuColores.Indigo100))
            Column(
                Modifier.weight(1f).padding(start = 12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                publicacion.respuestas.forEach { FilaRespuesta(it, viewModel::fotoAutor) }
                if (puedeInteractuar(publicacion)) {
                    if (navegacion.logueada) {
                        CampoResponder(publicacion, estado, viewModel)
                    } else {
                        Text(
                            "Ingresá para responder",
                            style = estilo(12, FontWeight.SemiBold),
                            color = EstuColores.Brand600,
                            modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(onClick = navegacion::ingresar),
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun FilaRespuesta(respuesta: RespuestaComunidad, cargarFoto: suspend (String) -> Bitmap?) {
    // `flex items-start gap-2 p-3 rounded-2xl bg-slate-50`.
    Row(
        Modifier
            .fillMaxWidth()
            .background(EstuColores.Slate50, RoundedCornerShape(16.dp))
            .padding(12.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        AvatarAutor(respuesta.autorFoto, respuesta.autor, cargarFoto)
        Column(Modifier.weight(1f)) {
            Text(
                buildAnnotatedString {
                    withStyle(SpanStyle(fontWeight = FontWeight.Bold, color = EstuColores.Slate700)) { append(respuesta.autor) }
                    withStyle(SpanStyle(color = EstuColores.Slate400)) {
                        append(" · ")
                        append(respuesta.relacionNombre)
                        if (respuesta.estado == Publicacion.ESTADO_PENDIENTE) append(" · en moderación")
                    }
                },
                style = estilo(11),
            )
            Text(respuesta.texto, style = estilo(14), color = EstuColores.Slate600, modifier = Modifier.padding(top = 2.dp))
        }
    }
}

/**
 * `parciales/avatar_autor.html`: la foto de quien escribió (`autor_foto`)
 * o, sin foto o mientras baja, sus iniciales sobre el degradé.
 */
@Composable
private fun AvatarAutor(url: String?, alias: String, cargarFoto: suspend (String) -> Bitmap?) {
    val foto by produceState<Bitmap?>(initialValue = null, url) {
        value = url?.let { cargarFoto(it) }
    }
    AvatarUsuario(foto, inicialesAutor(alias), tamanio = 32.dp, tamanioTexto = 12.sp)
}

/** `parciales/dialogo_denunciar.html`: elegir el motivo antes de enviar. */
@Composable
private fun DialogoDenunciar(titulo: String, onDenunciar: (String) -> Unit, onCancelar: () -> Unit) {
    var motivo by rememberSaveable { mutableStateOf<String?>(null) }
    Dialog(onDismissRequest = onCancelar) {
        Column(
            Modifier
                .fillMaxWidth()
                .background(Color.White, FormaTarjeta)
                .verticalScroll(rememberScrollState())
                .padding(24.dp),
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                Box(
                    Modifier.size(40.dp).background(EstuColores.Rose50, CircleShape),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Outlined.Flag, null, tint = EstuColores.Rose600, modifier = Modifier.size(20.dp))
                }
                Column(Modifier.weight(1f)) {
                    Text("Denunciar publicación", style = estiloDisplay(20, FontWeight.ExtraBold), color = EstuColores.Slate900)
                    Text(
                        "¿Qué problema tiene «$titulo»? El equipo la va a revisar.",
                        style = estilo(14),
                        color = EstuColores.Slate600,
                        modifier = Modifier.padding(top = 4.dp),
                    )
                }
            }
            Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                MOTIVOS_DENUNCIA.forEach { opcion ->
                    val elegido = opcion == motivo
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .border(1.dp, if (elegido) EstuColores.Indigo200 else EstuColores.Slate200, RoundedCornerShape(12.dp))
                            .background(if (elegido) EstuColores.Indigo50 else Color.White, RoundedCornerShape(12.dp))
                            .selectable(selected = elegido, role = Role.RadioButton) { motivo = opcion }
                            .padding(horizontal = 8.dp, vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(
                            selected = elegido,
                            onClick = null,
                            colors = RadioButtonDefaults.colors(selectedColor = EstuColores.Indigo600),
                        )
                        Text(opcion, style = estilo(14, FontWeight.SemiBold), color = EstuColores.Slate700)
                    }
                }
            }
            Row(
                Modifier.fillMaxWidth().padding(top = 24.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.End),
            ) {
                BotonDialogo("Cancelar", fondo = Color.White, color = EstuColores.Slate700, borde = true, onClick = onCancelar)
                val elegido = motivo
                BotonDialogo(
                    "Denunciar",
                    fondo = if (elegido != null) EstuColores.Rose600 else EstuColores.Rose300,
                    color = Color.White,
                    habilitado = elegido != null,
                    onClick = { if (elegido != null) onDenunciar(elegido) },
                )
            }
        }
    }
}

@Composable
private fun BotonDialogo(
    texto: String,
    fondo: Color,
    color: Color,
    borde: Boolean = false,
    habilitado: Boolean = true,
    onClick: () -> Unit,
) {
    Text(
        texto,
        style = estilo(14, FontWeight.SemiBold),
        color = color,
        modifier = Modifier
            .clip(CircleShape)
            .background(fondo, CircleShape)
            .then(if (borde) Modifier.border(1.dp, EstuColores.Slate200, CircleShape) else Modifier)
            .clickable(enabled = habilitado, role = Role.Button, onClick = onClick)
            .padding(horizontal = 20.dp, vertical = 10.dp),
    )
}

@Composable
private fun CampoResponder(publicacion: Publicacion, estado: ComunidadUiState, viewModel: ComunidadViewModel) {
    val borrador = estado.borradores[publicacion.id] ?: BorradorRespuesta()
    val enviando = estado.ocupada == publicacion.id
    val relaciones = estado.opciones?.relaciones.orEmpty().map { it.valor to it.etiqueta }
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        OutlinedTextField(
            value = borrador.texto,
            onValueChange = { texto -> viewModel.cambiarBorrador(publicacion.id) { it.copy(texto = texto) } },
            placeholder = { Text("Escribí una respuesta…", style = estilo(14), color = EstuColores.Slate400) },
            textStyle = estilo(14),
            shape = RoundedCornerShape(20.dp),
            colors = coloresCampo(),
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
            modifier = Modifier.fillMaxWidth().semantics { contentDescription = "Tu respuesta" },
        )
        // Rol a la izquierda y «Responder» al final de la fila.
        Row(
            Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Box(Modifier.weight(1f)) {
                if (relaciones.isNotEmpty()) {
                    SelectorPildora(
                        opciones = relaciones,
                        elegida = borrador.relacion,
                        descripcion = "Tu relación",
                        onElegir = { valor -> viewModel.cambiarBorrador(publicacion.id) { it.copy(relacion = valor) } },
                    )
                }
            }
            Box(
                Modifier
                    .clip(CircleShape)
                    .background(EstuColores.Indigo600, CircleShape)
                    .clickable(enabled = !enviando) { viewModel.responder(publicacion) }
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    "Responder",
                    style = estilo(12, FontWeight.SemiBold),
                    color = if (enviando) Color.Transparent else Color.White,
                )
                if (enviando) CircularProgressIndicator(Modifier.size(14.dp), color = Color.White, strokeWidth = 2.dp)
            }
        }
    }
}

@Composable
private fun SinPublicaciones(logueada: Boolean, onCrear: () -> Unit) {
    Tarjeta(relleno = 40) {
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
            Text("Todavía no hay publicaciones acá", style = estiloDisplay(16, FontWeight.Bold), color = EstuColores.Slate900)
            Text(
                "Sé la primera persona en preguntar.",
                style = estilo(14),
                color = EstuColores.Slate500,
                modifier = Modifier.padding(top = 4.dp),
            )
            if (logueada) {
                BotonPrincipal("Crear consulta", onClick = onCrear, icono = null, modifier = Modifier.padding(top = 16.dp))
            }
        }
    }
}

@Composable
private fun Paginacion(pagina: Int, paginas: Int, onIr: (Int) -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(top = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (pagina > 1) ChipPagina("← Anterior") { onIr(pagina - 1) }
        Text("Página $pagina de $paginas", style = estilo(14), color = EstuColores.Slate500)
        if (pagina < paginas) ChipPagina("Siguiente →") { onIr(pagina + 1) }
    }
}

@Composable
private fun ChipPagina(texto: String, onClick: () -> Unit) {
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

// ---------------------------------------------------------------------
// Columna lateral: normas, temas y test
// ---------------------------------------------------------------------

@Composable
private fun Normas() {
    Tarjeta {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Icon(Icons.Outlined.VerifiedUser, null, tint = EstuColores.Emerald600, modifier = Modifier.size(16.dp))
            Text("Normas de la comunidad", style = estiloDisplay(16, FontWeight.Bold), color = EstuColores.Slate900)
        }
        Column(Modifier.padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Norma(Icons.Outlined.Check, EstuColores.Emerald600, "Contá tu experiencia con respeto y aclará tu relación con el instituto.")
            Norma(Icons.Outlined.Close, EstuColores.Rose500, "Sin insultos, discriminación ni acusaciones sin sustento.")
            Norma(Icons.Outlined.Close, EstuColores.Rose500, "Sin datos personales de terceros (ni nombres de docentes o alumnos).")
            Norma(
                Icons.Outlined.Public,
                EstuColores.Brand600,
                "Las publicaciones y respuestas son públicas al instante y pueden ser denunciadas si incumplen las normas.",
            )
            Norma(Icons.Outlined.Paid, EstuColores.Brand600, "Los institutos no pueden borrar ni pagar para ocultar reseñas.")
        }
    }
}

@Composable
private fun Norma(icono: ImageVector, color: Color, texto: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Icon(icono, null, tint = color, modifier = Modifier.padding(top = 2.dp).size(14.dp))
        Text(texto, style = estilo(12, alto = 1.625f), color = EstuColores.Slate600)
    }
}

@Composable
private fun TemasPopulares(temas: List<String>, onTema: (String) -> Unit) {
    Tarjeta {
        Text("Temas populares", style = estiloDisplay(16, FontWeight.Bold), color = EstuColores.Slate900)
        FlowRow(
            Modifier.padding(top = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            temas.forEach { tema -> ChipFiltro(etiquetaTema(tema), activo = false, onClick = { onTema(tema) }) }
        }
    }
}

@Composable
private fun TarjetaTest(onTest: () -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .background(Brush.linearGradient(listOf(EstuColores.Brand600, EstuColores.Indigo600)), FormaTarjeta)
            .padding(20.dp),
    ) {
        Icon(Icons.Outlined.Explore, null, tint = Color.White, modifier = Modifier.size(24.dp))
        Text(
            "¿Todavía no sabés qué estudiar?",
            style = estiloDisplay(18, FontWeight.Bold),
            color = Color.White,
            modifier = Modifier.padding(top = 8.dp),
        )
        Text(
            "Hacé el test vocacional y llegá a la comunidad con más claridad.",
            style = estilo(14),
            color = Color.White.copy(alpha = 0.85f),
            modifier = Modifier.padding(top = 4.dp),
        )
        Row(
            Modifier
                .padding(top = 16.dp)
                .clip(CircleShape)
                .background(Color.White, CircleShape)
                .clickable(onClick = onTest)
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Text("Hacer el test", style = estilo(14, FontWeight.SemiBold), color = EstuColores.Brand700)
            Icon(Icons.AutoMirrored.Outlined.ArrowForward, null, tint = EstuColores.Brand700, modifier = Modifier.size(16.dp))
        }
    }
}

// ---------------------------------------------------------------------
// Crear consulta / Escribir reseña
// ---------------------------------------------------------------------

@Composable
private fun FormularioPublicar(estado: ComunidadUiState, viewModel: ComunidadViewModel) {
    val formulario = estado.formulario
    val opciones = estado.opciones
    val errores = estado.errores
    Column(
        Modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .imePadding()
            .padding(start = 24.dp, end = 24.dp, bottom = 32.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(verticalAlignment = Alignment.Top, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(Icons.Outlined.AddComment, null, tint = EstuColores.Indigo600, modifier = Modifier.size(16.dp))
                    Text(
                        "COMUNIDAD",
                        style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                        color = EstuColores.Indigo600,
                    )
                }
                Text(
                    tituloFormulario(formulario.tipo),
                    style = estiloDisplay(24),
                    color = EstuColores.Slate900,
                    modifier = Modifier.padding(top = 4.dp),
                )
                Text(
                    "Tu aporte se publica al instante y lo ven todos.",
                    style = estilo(14),
                    color = EstuColores.Slate500,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
            Box(
                Modifier
                    .size(36.dp)
                    .clip(CircleShape)
                    .background(EstuColores.Slate100, CircleShape)
                    .clickable(onClick = viewModel::cerrarFormulario)
                    .semantics { contentDescription = "Cerrar" },
                contentAlignment = Alignment.Center,
            ) {
                Icon(Icons.Outlined.Close, null, tint = EstuColores.Slate600, modifier = Modifier.size(16.dp))
            }
        }

        errores[CAMPO_GENERAL]?.let {
            Text(
                it,
                style = estilo(12, FontWeight.SemiBold),
                color = EstuColores.Rose600,
                modifier = Modifier
                    .fillMaxWidth()
                    .background(EstuColores.Rose50, RoundedCornerShape(12.dp))
                    .border(1.dp, EstuColores.Rose200, RoundedCornerShape(12.dp))
                    .padding(12.dp),
            )
        }

        // Tipo: dos opciones (`filtro-check`).
        Column {
            Etiqueta("¿Qué querés publicar?")
            Row(Modifier.padding(top = 4.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                (opciones?.tipos ?: emptyList()).forEach { tipo ->
                    val elegido = tipo.valor == formulario.tipo
                    Row(
                        Modifier
                            .weight(1f)
                            .clip(RoundedCornerShape(12.dp))
                            .border(1.dp, if (elegido) EstuColores.Indigo200 else EstuColores.Slate200, RoundedCornerShape(12.dp))
                            .background(if (elegido) EstuColores.Indigo50 else Color.White, RoundedCornerShape(12.dp))
                            .selectable(selected = elegido, role = Role.RadioButton) {
                                viewModel.cambiarFormulario { it.copy(tipo = tipo.valor) }
                            }
                            .padding(horizontal = 8.dp, vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(
                            selected = elegido,
                            onClick = null,
                            colors = RadioButtonDefaults.colors(selectedColor = EstuColores.Indigo600),
                        )
                        Text(tipo.etiqueta, style = estilo(14, FontWeight.SemiBold), color = EstuColores.Slate700)
                    }
                }
            }
            errores[CAMPO_TIPO]?.let { ErrorCampo(it) }
        }

        if (formulario.esResena) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Column(Modifier.weight(2f)) {
                    Etiqueta("Instituto")
                    SelectorInstituto(
                        institutos = opciones?.institutos.orEmpty(),
                        elegido = formulario.instituto,
                        error = errores[CAMPO_INSTITUTO] != null,
                        onElegir = { instituto -> viewModel.cambiarFormulario { it.copy(instituto = instituto) } },
                    )
                    errores[CAMPO_INSTITUTO]?.let { ErrorCampo(it) }
                }
                Column(Modifier.weight(1f)) {
                    Etiqueta("Puntaje")
                    SelectorCampo(
                        opciones = listOf<Pair<Int?, String>>(null to "—") + (5 downTo 1).map { it to "$it ★" },
                        elegida = formulario.puntaje,
                        descripcion = "Puntaje",
                        error = errores[CAMPO_PUNTAJE] != null,
                        onElegir = { puntaje -> viewModel.cambiarFormulario { it.copy(puntaje = puntaje) } },
                    )
                    errores[CAMPO_PUNTAJE]?.let { ErrorCampo(it) }
                }
            }
        } else {
            Column {
                Etiqueta("Categoría")
                SelectorCampo(
                    opciones = listOf("" to "Elegí una categoría") +
                        opciones?.categoriasConsulta.orEmpty().map { it.valor to it.etiqueta },
                    elegida = formulario.categoria,
                    descripcion = "Categoría",
                    error = errores[CAMPO_CATEGORIA] != null,
                    onElegir = { categoria -> viewModel.cambiarFormulario { it.copy(categoria = categoria) } },
                )
                errores[CAMPO_CATEGORIA]?.let { ErrorCampo(it) }
            }
        }

        Column {
            Etiqueta("Título")
            OutlinedTextField(
                value = formulario.titulo,
                onValueChange = { texto -> viewModel.cambiarFormulario { it.copy(titulo = texto.take(LARGO_MAXIMO_TITULO)) } },
                placeholder = { Text("Ej.: ¿Se puede cursar Enfermería trabajando?", style = estilo(14), color = EstuColores.Slate400) },
                singleLine = true,
                isError = errores[CAMPO_TITULO] != null,
                textStyle = estilo(14),
                shape = RoundedCornerShape(12.dp),
                colors = coloresCampo(),
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
                modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
            )
            errores[CAMPO_TITULO]?.let { ErrorCampo(it) }
        }
        Column {
            Etiqueta("Detalle")
            OutlinedTextField(
                value = formulario.texto,
                onValueChange = { texto -> viewModel.cambiarFormulario { it.copy(texto = texto) } },
                placeholder = {
                    Text("Contá tu duda o tu experiencia…", style = estilo(14), color = EstuColores.Slate400)
                },
                minLines = 4,
                isError = errores[CAMPO_TEXTO] != null,
                textStyle = estilo(14),
                shape = RoundedCornerShape(12.dp),
                colors = coloresCampo(),
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
                modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
            )
            errores[CAMPO_TEXTO]?.let { ErrorCampo(it) }
        }
        Column {
            Etiqueta("Tu relación con el tema")
            SelectorCampo(
                opciones = opciones?.relaciones.orEmpty().map { it.valor to it.etiqueta },
                elegida = formulario.relacion,
                descripcion = "Tu relación con el tema",
                error = errores[CAMPO_RELACION] != null,
                onElegir = { relacion -> viewModel.cambiarFormulario { it.copy(relacion = relacion) } },
            )
            errores[CAMPO_RELACION]?.let { ErrorCampo(it) }
        }

        Column {
            Row(
                Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .background(EstuColores.Slate50, RoundedCornerShape(12.dp))
                    .border(1.dp, EstuColores.Slate200, RoundedCornerShape(12.dp))
                    .selectable(selected = formulario.normas, role = Role.Checkbox) {
                        viewModel.cambiarFormulario { it.copy(normas = !it.normas) }
                    }
                    .padding(horizontal = 4.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Checkbox(
                    checked = formulario.normas,
                    onCheckedChange = null,
                    colors = CheckboxDefaults.colors(
                        checkedColor = EstuColores.Brand600,
                        uncheckedColor = if (errores[CAMPO_NORMAS] != null) EstuColores.Rose500 else EstuColores.Slate300,
                    ),
                    modifier = Modifier.padding(8.dp),
                )
                Text(
                    "Acepto las normas de la comunidad: sin datos personales de terceros, insultos ni publicidad.",
                    style = estilo(12, alto = 1.375f),
                    color = EstuColores.Slate600,
                    modifier = Modifier.padding(end = 8.dp),
                )
            }
            errores[CAMPO_NORMAS]?.let { ErrorCampo(it) }
        }

        BotonPrincipal(
            texto = "Publicar",
            onClick = viewModel::publicar,
            cargando = estado.enviando,
            icono = null,
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

@Composable
private fun Etiqueta(texto: String) {
    Text(texto, style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate600)
}

@Composable
private fun ErrorCampo(texto: String) {
    Text(texto, style = estilo(12), color = EstuColores.Rose600, modifier = Modifier.padding(top = 4.dp))
}

/** Campo con el aspecto de los `<select>` del formulario. */
@Composable
private fun CajaSelector(texto: String, error: Boolean, descripcion: String, onClick: () -> Unit) {
    val forma = RoundedCornerShape(12.dp)
    Row(
        Modifier
            .padding(top = 4.dp)
            .fillMaxWidth()
            .heightIn(min = 48.dp)
            .clip(forma)
            .background(Color.White, forma)
            .border(1.dp, if (error) EstuColores.Rose500 else EstuColores.Slate200, forma)
            .clickable(role = Role.DropdownList, onClick = onClick)
            .semantics { contentDescription = "$descripcion: $texto" }
            .padding(start = 16.dp, end = 10.dp, top = 12.dp, bottom = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            texto,
            style = estilo(14),
            color = EstuColores.Slate800,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f),
        )
        Icon(Icons.Outlined.ExpandMore, null, tint = EstuColores.Slate500, modifier = Modifier.size(18.dp))
    }
}

@Composable
private fun <T> SelectorCampo(
    opciones: List<Pair<T, String>>,
    elegida: T,
    descripcion: String,
    error: Boolean,
    onElegir: (T) -> Unit,
) {
    var abierto by remember { mutableStateOf(false) }
    val texto = opciones.firstOrNull { it.first == elegida }?.second ?: opciones.firstOrNull()?.second.orEmpty()
    Box {
        CajaSelector(texto, error, descripcion) { abierto = true }
        DropdownMenu(
            expanded = abierto,
            onDismissRequest = { abierto = false },
            containerColor = Color.White,
            modifier = Modifier.heightIn(max = 360.dp),
        ) {
            opciones.forEach { (valor, nombre) ->
                DropdownMenuItem(
                    text = {
                        Text(
                            nombre,
                            style = estilo(14, if (valor == elegida) FontWeight.SemiBold else FontWeight.Normal),
                            color = if (valor == elegida) EstuColores.Brand600 else EstuColores.Slate800,
                        )
                    },
                    onClick = {
                        abierto = false
                        onElegir(valor)
                    },
                )
            }
        }
    }
}

/** Selector de instituto con un campo para filtrar por nombre (decisión del Bloque 7). */
@Composable
private fun SelectorInstituto(
    institutos: List<InstitutoResena>,
    elegido: InstitutoResena?,
    error: Boolean,
    onElegir: (InstitutoResena) -> Unit,
) {
    var abierto by rememberSaveable { mutableStateOf(false) }
    CajaSelector(elegido?.nombre ?: "Elegí el instituto", error, "Instituto") { abierto = true }
    if (!abierto) return
    var filtro by rememberSaveable { mutableStateOf("") }
    val visibles = remember(institutos, filtro) { filtrarInstitutos(institutos, filtro) }
    Dialog(onDismissRequest = { abierto = false }) {
        Column(
            Modifier
                .fillMaxWidth()
                .heightIn(max = 560.dp)
                .background(Color.White, FormaTarjeta)
                .padding(16.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Elegí el instituto", style = estiloDisplay(18, FontWeight.Bold), color = EstuColores.Slate900, modifier = Modifier.weight(1f))
                Box(
                    Modifier
                        .size(32.dp)
                        .clip(CircleShape)
                        .background(EstuColores.Slate100, CircleShape)
                        .clickable { abierto = false }
                        .semantics { contentDescription = "Cerrar" },
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Outlined.Close, null, tint = EstuColores.Slate600, modifier = Modifier.size(16.dp))
                }
            }
            OutlinedTextField(
                value = filtro,
                onValueChange = { filtro = it },
                placeholder = { Text("Buscar por nombre…", style = estilo(14), color = EstuColores.Slate400) },
                leadingIcon = { Icon(Icons.Outlined.Search, null, tint = EstuColores.Slate400, modifier = Modifier.size(16.dp)) },
                singleLine = true,
                textStyle = estilo(14),
                shape = CircleShape,
                colors = coloresCampo(),
                modifier = Modifier.fillMaxWidth().padding(top = 12.dp, bottom = 8.dp),
            )
            if (visibles.isEmpty()) {
                Text(
                    "No encontramos institutos con ese nombre.",
                    style = estilo(14),
                    color = EstuColores.Slate500,
                    modifier = Modifier.padding(vertical = 16.dp),
                )
            } else {
                LazyColumn(Modifier.fillMaxWidth()) {
                    items(visibles, key = { it.id }) { instituto ->
                        val actual = instituto.id == elegido?.id
                        Text(
                            instituto.nombre,
                            style = estilo(14, if (actual) FontWeight.SemiBold else FontWeight.Normal),
                            color = if (actual) EstuColores.Brand600 else EstuColores.Slate800,
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .clickable {
                                    onElegir(instituto)
                                    abierto = false
                                }
                                .padding(horizontal = 12.dp, vertical = 12.dp),
                        )
                    }
                }
            }
        }
    }
}

