package ar.com.estuguia.ui.screens.admin

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.OpenInNew
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.Archive
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.ExpandLess
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.Link
import androidx.compose.material.icons.outlined.Save
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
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
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.CarreraEditor
import ar.com.estuguia.data.model.OpcionesEditor
import ar.com.estuguia.ui.componentes.CampoFecha
import ar.com.estuguia.ui.componentes.CampoSeleccion
import ar.com.estuguia.ui.componentes.CampoTexto
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.DialogoConfirmar
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.Pildora
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.formato.fechaDosDigitos
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstuColores

/**
 * `/panel/carreras/<id>/`: datos, fuente, sedes e inscripción de una
 * carrera, con los textos, las reglas y la auditoría de la web.
 */
@Composable
fun EditorCarreraScreen(
    onSalir: () -> Unit,
    onFicha: (Int) -> Unit,
    viewModel: EditorCarreraViewModel = viewModel(factory = EditorCarreraViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val mensajero = LocalMensajero.current
    val uri = LocalUriHandler.current
    val abrir: (String) -> Unit = { url ->
        runCatching { uri.openUri(url) }
            .onFailure { mensajero.mostrar("No se pudo abrir el enlace.", TipoMensaje.Error) }
    }

    LaunchedEffect(viewModel) {
        viewModel.eventos.collect { evento ->
            when (evento) {
                is EventoEditor.Mensaje -> mensajero.mostrar(evento.aviso.texto, evento.aviso.tipo)
                EventoEditor.Salir -> onSalir()
                is EventoEditor.AbrirCarrera -> Unit // Solo la manda «Nueva carrera».
            }
        }
    }
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }
    BackHandler(enabled = estado.hayCambios, onBack = viewModel::salir)

    val carrera = estado.carrera
    val opciones = estado.opciones
    when {
        carrera != null && opciones != null -> Column(
            Modifier.fillMaxSize().background(EstuColores.Slate50).imePadding(),
        ) {
            Contenido(carrera, opciones, estado, viewModel, abrir, onFicha, Modifier.weight(1f))
            BarraAcciones(carrera, estado, viewModel)
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }

    if (estado.confirmarBaja && carrera != null) {
        DialogoConfirmar(textoConfirmarBaja(carrera), viewModel::confirmarBaja, viewModel::cancelarBaja)
    }
    estado.oferta?.let { fila ->
        HojaOferta(
            fila = fila,
            sedes = carrera?.sedes.orEmpty(),
            modalidades = opciones?.modalidades.orEmpty(),
            errores = estado.erroresOfertas.trasCambio(estado.formulario.ofertas, listOf(fila))
                .filas[fila.clave].orEmpty(),
            onCambiar = viewModel::editarOferta,
            onListo = viewModel::aceptarOferta,
            onCerrar = viewModel::cerrarHoja,
        )
    }
    estado.periodo?.let { fila ->
        HojaPeriodo(
            fila = fila,
            errores = estado.erroresPeriodos.trasCambio(estado.formulario.periodos, listOf(fila))
                .filas[fila.clave].orEmpty(),
            onCambiar = viewModel::editarPeriodo,
            onListo = viewModel::aceptarPeriodo,
            onCerrar = viewModel::cerrarHoja,
        )
    }
    if (estado.confirmarSalir) {
        DialogoConfirmar(SALIR_SIN_GUARDAR, viewModel::confirmarSalir, viewModel::cancelarSalir)
    }
}

private val TECLADO_TEXTO =
    KeyboardOptions(capitalization = KeyboardCapitalization.Sentences, imeAction = ImeAction.Next)

@Composable
private fun Contenido(
    carrera: CarreraEditor,
    opciones: OpcionesEditor,
    estado: EditorCarreraUiState,
    viewModel: EditorCarreraViewModel,
    abrir: (String) -> Unit,
    onFicha: (Int) -> Unit,
    modifier: Modifier,
) {
    val anclas = remember { CampoCarrera.entries.associateWith { BringIntoViewRequester() } }
    val anclaGeneral = remember { BringIntoViewRequester() }
    val anclaOfertas = remember { BringIntoViewRequester() }
    val anclaPeriodos = remember { BringIntoViewRequester() }
    // Cada rechazo lleva una sola vez al primer campo marcado.
    var rechazosVistos by remember { mutableIntStateOf(estado.rechazos) }
    LaunchedEffect(estado.rechazos) {
        if (estado.rechazos == rechazosVistos) return@LaunchedEffect
        rechazosVistos = estado.rechazos
        val primero = CampoCarrera.entries.firstOrNull { it in estado.errores }
        when {
            estado.errorGeneral != null -> anclaGeneral.bringIntoView()
            primero != null -> anclas.getValue(primero).bringIntoView()
            estado.erroresOfertas.hay -> anclaOfertas.bringIntoView()
            estado.erroresPeriodos.hay -> anclaPeriodos.bringIntoView()
        }
    }
    val ancla: (CampoCarrera) -> Modifier = { campo ->
        Modifier.fillMaxWidth().bringIntoViewRequester(anclas.getValue(campo))
    }

    Column(
        modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(start = 16.dp, end = 16.dp, top = 20.dp, bottom = 24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Encabezado(carrera, viewModel::salir) { onFicha(carrera.id) }
        textoFaltan(carrera)?.let { Recuadro(it, EstuColores.Amber50, EstuColores.Amber200, EstuColores.Amber700) }
        estado.errorGeneral?.let {
            Recuadro(
                it, EstuColores.Rose50, EstuColores.Rose200, EstuColores.Rose700,
                Modifier.bringIntoViewRequester(anclaGeneral),
            )
        }

        val formulario = estado.formulario
        val habilitado = estado.enviando == null
        Seccion("Datos de la carrera") {
            CampoTexto(
                etiqueta = "Nombre de la carrera",
                valor = formulario.nombre,
                onValor = { valor -> viewModel.cambiar { it.copy(nombre = valor) } },
                error = estado.errores[CampoCarrera.Nombre],
                habilitado = habilitado,
                opcionesTeclado = TECLADO_TEXTO,
                modifier = ancla(CampoCarrera.Nombre),
            )
            CampoTexto(
                etiqueta = "Título que otorga",
                valor = formulario.titulo,
                onValor = { valor -> viewModel.cambiar { it.copy(titulo = valor) } },
                placeholder = "Ej.: Técnico/a Superior en Análisis de Sistemas",
                error = estado.errores[CampoCarrera.Titulo],
                habilitado = habilitado,
                opcionesTeclado = TECLADO_TEXTO,
                modifier = ancla(CampoCarrera.Titulo),
            )
            CampoSeleccion(
                etiqueta = "Área de estudio",
                opciones = remember(opciones) {
                    listOf<Pair<Int?, String>>(null to SIN_AREA) + opciones.areas.map { it.id to it.etiqueta }
                },
                elegida = formulario.area,
                onElegir = { valor -> viewModel.cambiar { it.copy(area = valor) } },
                error = estado.errores[CampoCarrera.Area],
                habilitado = habilitado,
                modifier = ancla(CampoCarrera.Area),
            )
            CampoTexto(
                etiqueta = "Duración (años)",
                valor = formulario.duracion,
                onValor = { valor -> viewModel.cambiar { it.copy(duracion = valor) } },
                placeholder = "Ej.: 3",
                error = estado.errores[CampoCarrera.Duracion],
                habilitado = habilitado,
                opcionesTeclado = KeyboardOptions(keyboardType = KeyboardType.Decimal, imeAction = ImeAction.Next),
                modifier = ancla(CampoCarrera.Duracion),
            )
            CampoTexto(
                etiqueta = "Requisitos de ingreso",
                valor = formulario.requisitos,
                onValor = { valor -> viewModel.cambiar { it.copy(requisitos = valor) } },
                placeholder = "Ej.: secundario completo.",
                error = estado.errores[CampoCarrera.Requisitos],
                habilitado = habilitado,
                lineas = 3,
                opcionesTeclado = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
                modifier = ancla(CampoCarrera.Requisitos),
            )
        }

        Seccion(
            "Fuente del dato",
            "De dónde sale la información. Queda registrada en la auditoría de cada cambio.",
        ) {
            CampoSeleccion(
                etiqueta = "Fuente del dato",
                opciones = remember(opciones) { opciones.fuentes.map { it.id to it.etiqueta } },
                elegida = formulario.fuente,
                onElegir = { valor -> viewModel.cambiar { it.copy(fuente = valor) } },
                error = estado.errores[CampoCarrera.Fuente],
                habilitado = habilitado,
                buscador = true,
                modifier = ancla(CampoCarrera.Fuente),
            )
            Text(
                "O cargá una fuente nueva abajo: reemplaza a esta.",
                style = estilo(12),
                color = EstuColores.Slate500,
            )
            if (fuenteEsEnlace(carrera.fuente.urlODocumento)) {
                Enlace("Abrir la fuente actual", Icons.Outlined.Link) { abrir(carrera.fuente.urlODocumento) }
            }
            FuenteNueva(opciones, estado, viewModel, ancla)
        }

        Seccion(
            "Dónde se dicta",
            "Sede, modalidad y turnos. Solo se pueden elegir sedes de ${carrera.instituto}.",
            Modifier.bringIntoViewRequester(anclaOfertas),
        ) {
            if (carrera.sedes.isEmpty()) {
                Text(SIN_SEDES, style = estilo(14), color = EstuColores.Slate500)
            } else {
                ListaFilas(
                    filas = formulario.ofertas,
                    errores = estado.erroresOfertas,
                    textoAgregar = "Agregar sede",
                    habilitado = habilitado,
                    onAgregar = viewModel::agregarOferta,
                    onEditar = viewModel::editarOferta,
                    onQuitar = viewModel::quitarOferta,
                    titulo = { textoSede(it, carrera.sedes) },
                    detalle = { fila ->
                        val modalidad = opciones.modalidades.firstOrNull { it.valor == fila.modalidad }?.etiqueta
                        listOf(modalidad ?: "Sin modalidad", fila.turnos).filter { it.isNotBlank() }
                            .joinToString(" · ")
                    },
                )
            }
        }

        Seccion(
            "Inscripción",
            "Fechas por ciclo lectivo. Se guardan con la fuente de la carrera.",
            Modifier.bringIntoViewRequester(anclaPeriodos),
        ) {
            ListaFilas(
                filas = formulario.periodos,
                errores = estado.erroresPeriodos,
                textoAgregar = "Agregar período",
                habilitado = habilitado,
                onAgregar = viewModel::agregarPeriodo,
                onEditar = viewModel::editarPeriodo,
                onQuitar = viewModel::quitarPeriodo,
                titulo = { if (it.ciclo.isBlank()) "Sin ciclo lectivo" else "Ciclo lectivo ${it.ciclo}" },
                detalle = ::textoPeriodo,
            )
        }

        if (carrera.estado != "dada_de_baja") {
            BotonPanel(
                texto = "Dar de baja",
                icono = Icons.Outlined.Archive,
                variante = VarianteAccion.Peligro,
                habilitado = habilitado,
                enviando = estado.enviando == AccionEditor.Baja,
                onClick = viewModel::pedirBaja,
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Encabezado(carrera: CarreraEditor, onVolver: () -> Unit, onFicha: () -> Unit) {
    Column {
        Enlace("Volver al catálogo", Icons.AutoMirrored.Outlined.ArrowBack, EstuColores.Slate500, onVolver)
        Row(
            Modifier.padding(top = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Icon(Icons.Outlined.Edit, null, tint = EstuColores.Indigo600, modifier = Modifier.size(14.dp))
            Text(
                "EDITOR DE CARRERA",
                style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                color = EstuColores.Indigo600,
            )
        }
        Text(
            carrera.nombre,
            style = estiloDisplay(24),
            color = EstuColores.Slate900,
            modifier = Modifier.padding(top = 8.dp).semantics { heading() },
        )
        Text(
            carrera.instituto,
            style = estilo(14),
            color = EstuColores.Slate600,
            modifier = Modifier.padding(top = 4.dp),
        )
        FlowRow(
            Modifier.padding(top = 10.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            itemVerticalAlignment = Alignment.CenterVertically,
        ) {
            when (carrera.estado) {
                "publicada" -> Pildora(carrera.estadoNombre, EstuColores.Emerald50, EstuColores.Emerald700)
                "dada_de_baja" -> Pildora(carrera.estadoNombre, EstuColores.Rose50, EstuColores.Rose700)
                else -> Pildora(carrera.estadoNombre, EstuColores.Slate100, EstuColores.Slate600)
            }
            carrera.verificadoEn?.let {
                Text("Verificada el ${fechaDosDigitos(it)}", style = estilo(12), color = EstuColores.Slate500)
            }
            if (carrera.estado == "publicada") {
                Enlace("Ver ficha pública", Icons.AutoMirrored.Outlined.OpenInNew, onClick = onFicha)
            }
        }
    }
}

/** «Cargar una fuente nueva»: se despliega, como el `<details>` de la web. */
@Composable
private fun FuenteNueva(
    opciones: OpcionesEditor,
    estado: EditorCarreraUiState,
    viewModel: EditorCarreraViewModel,
    ancla: (CampoCarrera) -> Modifier,
) {
    val forma = RoundedCornerShape(16.dp)
    val formulario = estado.formulario
    val habilitado = estado.enviando == null
    Column(Modifier.fillMaxWidth().clip(forma).border(1.dp, EstuColores.Slate200, forma)) {
        Row(
            Modifier
                .fillMaxWidth()
                .clickable(role = Role.Button, onClick = viewModel::alternarFuenteNueva)
                .heightIn(min = 48.dp)
                .padding(horizontal = 16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                "Cargar una fuente nueva",
                style = estilo(14, FontWeight.SemiBold),
                color = EstuColores.Slate700,
                modifier = Modifier.weight(1f),
            )
            Icon(
                if (estado.fuenteNuevaAbierta) Icons.Outlined.ExpandLess else Icons.Outlined.ExpandMore,
                contentDescription = if (estado.fuenteNuevaAbierta) "Ocultar" else "Mostrar",
                tint = EstuColores.Slate500,
                modifier = Modifier.size(20.dp),
            )
        }
        if (estado.fuenteNuevaAbierta) {
            Column(
                Modifier.padding(start = 16.dp, end = 16.dp, bottom = 16.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                CampoSeleccion(
                    etiqueta = "Tipo de fuente",
                    opciones = remember(opciones) {
                        listOf("" to "Elegí el tipo") + opciones.tiposFuente.map { it.valor to it.etiqueta }
                    },
                    elegida = formulario.nuevaFuenteTipo,
                    onElegir = { valor -> viewModel.cambiar { it.copy(nuevaFuenteTipo = valor) } },
                    error = estado.errores[CampoCarrera.NuevaFuenteTipo],
                    habilitado = habilitado,
                    modifier = ancla(CampoCarrera.NuevaFuenteTipo),
                )
                CampoTexto(
                    etiqueta = "URL o documento",
                    valor = formulario.nuevaFuenteUrl,
                    onValor = { valor -> viewModel.cambiar { it.copy(nuevaFuenteUrl = valor) } },
                    placeholder = "https://… o nombre del documento",
                    error = estado.errores[CampoCarrera.NuevaFuenteUrl],
                    habilitado = habilitado,
                    opcionesTeclado = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                    modifier = ancla(CampoCarrera.NuevaFuenteUrl),
                )
                CampoFecha(
                    etiqueta = "Fecha de obtención",
                    fecha = formulario.nuevaFuenteFecha,
                    onFecha = { valor -> viewModel.cambiar { it.copy(nuevaFuenteFecha = valor) } },
                    error = estado.errores[CampoCarrera.NuevaFuenteFecha],
                    habilitado = habilitado,
                    modifier = ancla(CampoCarrera.NuevaFuenteFecha),
                )
            }
        }
    }
}

/** Los dos botones de guardar, siempre a la vista salvo con el teclado abierto. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun BarraAcciones(carrera: CarreraEditor, estado: EditorCarreraUiState, viewModel: EditorCarreraViewModel) {
    if (WindowInsets.isImeVisible) return
    val foco = LocalFocusManager.current
    val libre = estado.enviando == null
    Surface(color = Color.White, shadowElevation = 8.dp) {
        FlowRow(
            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.End),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            BotonPanel(
                texto = "Guardar cambios",
                icono = Icons.Outlined.Save,
                variante = VarianteAccion.Neutro,
                habilitado = libre,
                enviando = estado.enviando == AccionEditor.Guardar,
                onClick = {
                    foco.clearFocus()
                    viewModel.guardar()
                },
            )
            BotonPanel(
                texto = textoPublicar(carrera),
                icono = if (carrera.estado == "publicada") Icons.Outlined.Verified else Icons.AutoMirrored.Outlined.Send,
                variante = VarianteAccion.Ok,
                habilitado = libre,
                enviando = estado.enviando == AccionEditor.Publicar,
                onClick = {
                    foco.clearFocus()
                    viewModel.publicar()
                },
            )
        }
    }
}

@Composable
internal fun Seccion(
    titulo: String,
    texto: String? = null,
    modifier: Modifier = Modifier,
    contenido: @Composable ColumnScope.() -> Unit,
) {
    TarjetaFicha(modifier.fillMaxWidth(), bordeBlanco = true, relleno = 20.dp) {
        Text(
            titulo,
            style = estiloDisplay(18, FontWeight.Bold),
            color = EstuColores.Slate900,
            modifier = Modifier.semantics { heading() },
        )
        if (texto != null) {
            Text(texto, style = estilo(12), color = EstuColores.Slate500, modifier = Modifier.padding(top = 2.dp))
        }
        Column(
            Modifier.padding(top = 16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
            content = contenido,
        )
    }
}

@Composable
internal fun Recuadro(texto: String, fondo: Color, borde: Color, color: Color, modifier: Modifier = Modifier) {
    val forma = RoundedCornerShape(16.dp)
    Row(
        modifier.fillMaxWidth().background(fondo, forma).border(1.dp, borde, forma).padding(16.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Icon(Icons.Outlined.ErrorOutline, null, tint = color, modifier = Modifier.size(20.dp))
        Text(texto, style = estilo(14), color = color)
    }
}

@Composable
internal fun Enlace(
    texto: String,
    icono: ImageVector,
    color: Color = EstuColores.Brand600,
    onClick: () -> Unit,
) {
    Row(
        Modifier
            .clip(RoundedCornerShape(6.dp))
            .clickable(role = Role.Button, onClick = onClick)
            .heightIn(min = 40.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Icon(icono, null, tint = color, modifier = Modifier.size(16.dp))
        Text(texto, style = estilo(13, FontWeight.SemiBold), color = color)
    }
}
