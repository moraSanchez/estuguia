package ar.com.estuguia.ui.screens.admin

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.OpenInNew
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ExpandLess
import androidx.compose.material.icons.outlined.Save
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.ui.componentes.CampoFecha
import ar.com.estuguia.ui.componentes.CampoSeleccion
import ar.com.estuguia.ui.componentes.CampoTexto
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.Casilla
import ar.com.estuguia.ui.componentes.DialogoConfirmar
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.formato.ZONA_ARGENTINA
import ar.com.estuguia.ui.formato.fechaHoraDosDigitos
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstuColores
import java.time.LocalDate

/** Alta y edición de un instituto con sus sedes, como en el Django Admin. */
@Composable
fun EditorInstitutoScreen(
    onSalir: () -> Unit,
    onFicha: (Int) -> Unit,
    viewModel: EditorRegistroViewModel = viewModel(factory = EditorRegistroViewModel.FactoryInstituto),
) {
    EditorRegistro("Volver a institutos", onSalir, viewModel) { estado, opciones, campos ->
        estado.registro?.instituto?.let { instituto ->
            Enlace("Ver ficha pública", Icons.AutoMirrored.Outlined.OpenInNew) { onFicha(instituto.id) }
        }
        Seccion("Datos del instituto") {
            campos.Texto(Campo.NOMBRE, "Nombre", teclado = FRASES)
            campos.Texto(
                Campo.CUE, "CUE",
                ayuda = "Código Único de Establecimiento (código oficial).",
                teclado = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Next),
            )
            campos.Seleccion(Campo.GESTION, "Tipo de gestión")
            campos.Texto(Campo.SITIO_WEB, "Sitio web", placeholder = "https://…", teclado = URL)
        }
        Seccion("Canales oficiales de contacto", "Se muestran en la ficha.") {
            campos.Texto(Campo.EMAIL, "Correo de contacto", teclado = CORREO)
            campos.Texto(
                Campo.TELEFONO, "Teléfono",
                teclado = KeyboardOptions(keyboardType = KeyboardType.Phone, imeAction = ImeAction.Next),
            )
            campos.Texto(
                Campo.REDES, "Redes sociales",
                placeholder = "instagram: https://…",
                ayuda = "Una por línea, con el nombre de la red y su enlace.",
                teclado = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Default),
                lineas = 3,
            )
        }
        Seccion("Convenio y verificación") {
            campos.SiNo(Campo.CONVENIO_ACTIVO, "Convenio activo")
            campos.Fecha(Campo.VERIFICADO, "Verificado el", opcional = true, conHoy = true)
        }
        Seccion(
            "Sedes",
            "Al quitar una sede, las carreras que se dictan ahí pierden esa oferta.",
            Modifier.bringIntoViewRequester(campos.anclaSedes),
        ) {
            ListaFilas(
                filas = estado.formulario.sedes,
                errores = estado.erroresSedes,
                textoAgregar = "Agregar sede",
                habilitado = estado.habilitado,
                onAgregar = viewModel::agregarSede,
                onEditar = viewModel::editarSede,
                onQuitar = viewModel::quitarSede,
                titulo = { it.direccion.ifBlank { "Sin dirección" } },
                detalle = { detalleSede(it, opciones.localidades) },
            )
        }
        if (estado.registro?.puedeEditar == true) {
            Seccion(
                "Fuente de esta carga o modificación",
                "URL o documento de donde sale la información. Queda registrada en la auditoría.",
            ) {
                FuenteDelCambio(estado, campos)
            }
        }
    }

    val estado by viewModel.estado.collectAsStateWithLifecycle()
    estado.sede?.let { fila ->
        HojaSede(
            fila = fila,
            localidades = estado.opciones?.localidades.orEmpty(),
            errores = estado.erroresSedes.trasCambio(estado.formulario.sedes, listOf(fila))
                .filas[fila.clave].orEmpty(),
            onCambiar = viewModel::editarSede,
            onListo = viewModel::aceptarSede,
            onCerrar = viewModel::cerrarHoja,
        )
    }
}

/** Alta y edición de un convenio y su suscripción, como en el Django Admin. */
@Composable
fun EditorConvenioScreen(
    onSalir: () -> Unit,
    onInstituto: (Int) -> Unit,
    viewModel: EditorRegistroViewModel = viewModel(factory = EditorRegistroViewModel.FactoryConvenio),
) {
    EditorRegistro("Volver a convenios", onSalir, viewModel) { estado, _, campos ->
        val convenio = estado.registro?.convenio
        if (convenio != null) {
            Enlace("Abrir el instituto", Icons.AutoMirrored.Outlined.OpenInNew) { onInstituto(convenio.instituto) }
        }
        Seccion("Convenio") {
            campos.Seleccion(Campo.INSTITUTO, "Instituto", buscador = true)
            campos.Seleccion(Campo.TIPO, "Tipo")
            campos.Texto(
                Campo.EMAIL, "Correo de contacto",
                ayuda = "Contacto designado por el instituto (recibe las solicitudes de información).",
                teclado = CORREO,
            )
            campos.Fecha(Campo.FECHA_INICIO, "Fecha de inicio")
            campos.Seleccion(Campo.ESTADO, "Estado")
        }
        Seccion(
            "Suscripción institucional",
            "Se actualiza sola con los pagos aprobados de Mercado Pago. Un cambio manual queda en la auditoría.",
        ) {
            campos.Seleccion(Campo.PLAN, "Plan")
            campos.Seleccion(Campo.ESTADO_SUSCRIPCION, "Estado de la suscripción")
            campos.Fecha(Campo.SUSCRIPCION_INICIO, "Inicio del plan", opcional = true)
            campos.Fecha(
                Campo.SUSCRIPCION_VENCE, "Vencimiento / próxima renovación",
                opcional = true,
                ayuda = "Vacío en el Plan Básico: no vence.",
            )
            campos.SiNo(Campo.CANCELAR, "Pasa al Básico al vencer")
            if (convenio != null) {
                convenio.cancelacionSolicitadaEn?.let {
                    Nota("Cancelación pedida el ${fechaHoraDosDigitos(it)}")
                }
                Nota("Pagos con Mercado Pago: ${textoPagos(convenio)}")
            }
        }
    }
}

/** Agrega una carrera en borrador y sigue en su editor ([onCarrera]). */
@Composable
fun NuevaCarreraScreen(
    onSalir: () -> Unit,
    onCarrera: (Int) -> Unit,
    viewModel: EditorRegistroViewModel = viewModel(factory = EditorRegistroViewModel.FactoryCarreraNueva),
) {
    EditorRegistro("Volver al catálogo", onSalir, viewModel, onCarrera) { estado, _, campos ->
        Seccion(
            "Datos de la carrera",
            "Se agrega en borrador: no se ve en el sitio. Después completás el resto y la publicás.",
        ) {
            campos.Seleccion(Campo.INSTITUTO, "Instituto", buscador = true)
            campos.Texto(Campo.NOMBRE, "Nombre de la carrera", teclado = FRASES)
        }
        Seccion("Fuente del dato", "De dónde sale la información. Queda registrada en la auditoría.") {
            FuenteDelCambio(estado, campos)
        }
    }
}

private val FRASES =
    KeyboardOptions(capitalization = KeyboardCapitalization.Sentences, imeAction = ImeAction.Next)
private val URL = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Next)
private val CORREO = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Next)

/** Los campos del formulario, cada uno con su error y su ancla para ir hasta él. */
private class Campos(
    private val estado: EditorRegistroUiState,
    private val opciones: OpcionesRegistro,
    private val anclas: Map<String, BringIntoViewRequester>,
    val anclaSedes: BringIntoViewRequester,
    private val onCambiar: (String, String) -> Unit,
) {
    private fun ancla(campo: String): Modifier =
        Modifier.fillMaxWidth().then(anclas[campo]?.let { Modifier.bringIntoViewRequester(it) } ?: Modifier)

    @Composable
    fun Texto(
        campo: String,
        etiqueta: String,
        placeholder: String? = null,
        ayuda: String? = null,
        teclado: KeyboardOptions = KeyboardOptions.Default,
        lineas: Int = 1,
    ) {
        CampoTexto(
            etiqueta = etiqueta,
            valor = estado.formulario[campo],
            onValor = { onCambiar(campo, it) },
            placeholder = placeholder,
            error = estado.errores[campo],
            habilitado = estado.habilitado,
            opcionesTeclado = teclado,
            lineas = lineas,
            modifier = ancla(campo),
        )
        ayuda?.let { Nota(it) }
    }

    @Composable
    fun Seleccion(campo: String, etiqueta: String, buscador: Boolean = false) {
        CampoSeleccion(
            etiqueta = etiqueta,
            opciones = opciones.listas[campo].orEmpty(),
            elegida = estado.formulario[campo],
            onElegir = { onCambiar(campo, it) },
            error = estado.errores[campo],
            habilitado = estado.habilitado,
            buscador = buscador,
            modifier = ancla(campo),
        )
    }

    @OptIn(ExperimentalLayoutApi::class)
    @Composable
    fun Fecha(
        campo: String,
        etiqueta: String,
        opcional: Boolean = false,
        conHoy: Boolean = false,
        ayuda: String? = null,
    ) {
        val fecha = estado.formulario[campo]
        CampoFecha(
            etiqueta = etiqueta,
            fecha = fecha,
            onFecha = { onCambiar(campo, it) },
            error = estado.errores[campo],
            habilitado = estado.habilitado,
            modifier = ancla(campo),
        )
        ayuda?.let { Nota(it) }
        val quitar = opcional && fecha.isNotEmpty()
        if (estado.habilitado && (quitar || conHoy)) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                if (conHoy) {
                    Enlace("Hoy", Icons.Outlined.Verified) {
                        onCambiar(campo, LocalDate.now(ZONA_ARGENTINA).toString())
                    }
                }
                if (quitar) Enlace("Quitar la fecha", Icons.Outlined.Close) { onCambiar(campo, "") }
            }
        }
    }

    @Composable
    fun SiNo(campo: String, texto: String) {
        Casilla(
            texto = AnnotatedString(texto),
            marcada = estado.formulario[campo] == FormularioRegistro.SI,
            onCambio = { onCambiar(campo, FormularioRegistro.siNo(it)) },
            error = estado.errores[campo],
            habilitada = estado.habilitado,
            modifier = ancla(campo),
        )
    }
}

@Composable
private fun Nota(texto: String) = Text(texto, style = estilo(12), color = EstuColores.Slate500)

@Composable
private fun EditorRegistro(
    volver: String,
    onSalir: () -> Unit,
    viewModel: EditorRegistroViewModel,
    onCarrera: (Int) -> Unit = {},
    contenido: @Composable ColumnScope.(EditorRegistroUiState, OpcionesRegistro, Campos) -> Unit,
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val mensajero = LocalMensajero.current
    LaunchedEffect(viewModel) {
        viewModel.eventos.collect { evento ->
            when (evento) {
                is EventoEditor.Mensaje -> mensajero.mostrar(evento.aviso.texto, evento.aviso.tipo)
                EventoEditor.Salir -> onSalir()
                is EventoEditor.AbrirCarrera -> onCarrera(evento.id)
            }
        }
    }
    LifecycleResumeEffect(viewModel) {
        viewModel.alVolver()
        onPauseOrDispose { }
    }
    BackHandler(enabled = estado.hayCambios, onBack = viewModel::salir)

    val registro = estado.registro
    val opciones = estado.opciones
    val sinPermiso = estado.sinPermiso
    when {
        registro != null && opciones != null -> Column(
            Modifier.fillMaxSize().background(EstuColores.Slate50).imePadding(),
        ) {
            Formulario(volver, registro, opciones, estado, viewModel, Modifier.weight(1f), contenido)
            if (registro.puedeEditar) BarraGuardar(estado, viewModel)
        }
        sinPermiso != null -> Box(
            Modifier.fillMaxSize().background(EstuColores.Slate50).padding(24.dp),
            contentAlignment = Alignment.Center,
        ) {
            TextoVacio(sinPermiso)
        }
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }

    if (estado.confirmarSalir) {
        DialogoConfirmar(SALIR_SIN_GUARDAR, viewModel::confirmarSalir, viewModel::cancelarSalir)
    }
}

@Composable
private fun Formulario(
    volver: String,
    registro: Registro,
    opciones: OpcionesRegistro,
    estado: EditorRegistroUiState,
    viewModel: EditorRegistroViewModel,
    modifier: Modifier,
    contenido: @Composable ColumnScope.(EditorRegistroUiState, OpcionesRegistro, Campos) -> Unit,
) {
    val nombres = registro.formulario.valores.keys
    val anclas = remember(nombres) { nombres.associateWith { BringIntoViewRequester() } }
    val anclaGeneral = remember { BringIntoViewRequester() }
    val anclaSedes = remember { BringIntoViewRequester() }
    // Cada rechazo lleva una sola vez al primer campo marcado.
    var rechazosVistos by remember { mutableIntStateOf(estado.rechazos) }
    LaunchedEffect(estado.rechazos) {
        if (estado.rechazos == rechazosVistos) return@LaunchedEffect
        rechazosVistos = estado.rechazos
        // La fuente está al final, después de las sedes.
        val primero = nombres.firstOrNull { it in estado.errores }
        val esDeLaFuente = primero == Campo.FUENTE || primero in CAMPOS_FUENTE_NUEVA_REGISTRO
        when {
            estado.errorGeneral != null -> anclaGeneral.bringIntoView()
            primero != null && !(esDeLaFuente && estado.erroresSedes.hay) ->
                anclas.getValue(primero).bringIntoView()
            estado.erroresSedes.hay -> anclaSedes.bringIntoView()
        }
    }

    Column(
        modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(start = 16.dp, end = 16.dp, top = 20.dp, bottom = 24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Column {
            Enlace(volver, Icons.AutoMirrored.Outlined.ArrowBack, EstuColores.Slate500, viewModel::salir)
            Text(
                registro.titulo,
                style = estiloDisplay(24),
                color = EstuColores.Slate900,
                modifier = Modifier.padding(top = 8.dp).semantics { heading() },
            )
        }
        if (!registro.puedeEditar) {
            Recuadro(
                "Tu cuenta puede ver estos datos, pero no cambiarlos.",
                EstuColores.Amber50, EstuColores.Amber200, EstuColores.Amber700,
            )
        }
        estado.errorGeneral?.let {
            Recuadro(
                it, EstuColores.Rose50, EstuColores.Rose200, EstuColores.Rose700,
                Modifier.bringIntoViewRequester(anclaGeneral),
            )
        }
        contenido(estado, opciones, Campos(estado, opciones, anclas, anclaSedes, viewModel::cambiar))
    }
}

/** Elegir una fuente ya cargada o cargar una nueva, que reemplaza a esta. */
@Composable
private fun FuenteDelCambio(estado: EditorRegistroUiState, campos: Campos) {
    var abierta by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(estado.rechazos) {
        if (estado.errores.keys.any { it in CAMPOS_FUENTE_NUEVA_REGISTRO }) abierta = true
    }
    campos.Seleccion(Campo.FUENTE, "Fuente", buscador = true)
    Enlace(
        if (abierta) "Ocultar la fuente nueva" else "Cargar una fuente nueva",
        if (abierta) Icons.Outlined.ExpandLess else Icons.Outlined.Add,
    ) { abierta = !abierta }
    if (abierta) {
        Nota("Si la completás, reemplaza a la de arriba.")
        campos.Seleccion(Campo.FUENTE_TIPO, "Tipo de fuente")
        campos.Texto(
            Campo.FUENTE_URL, "URL o documento",
            placeholder = "https://… o nombre del documento",
            teclado = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
        )
        campos.Fecha(Campo.FUENTE_FECHA, "Fecha de obtención")
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun BarraGuardar(estado: EditorRegistroUiState, viewModel: EditorRegistroViewModel) {
    if (WindowInsets.isImeVisible) return
    val foco = LocalFocusManager.current
    Surface(color = Color.White, shadowElevation = 8.dp) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.End,
        ) {
            BotonPanel(
                texto = if (viewModel.esNuevo) "Agregar" else "Guardar cambios",
                icono = Icons.Outlined.Save,
                variante = VarianteAccion.Ok,
                habilitado = !estado.enviando,
                enviando = estado.enviando,
                onClick = {
                    foco.clearFocus()
                    viewModel.guardar()
                },
            )
        }
    }
}

@Composable
private fun HojaSede(
    fila: FilaSede,
    localidades: List<Pair<Int?, String>>,
    errores: Map<String, String>,
    onCambiar: (FilaSede) -> Unit,
    onListo: () -> Unit,
    onCerrar: () -> Unit,
) {
    HojaFila(
        titulo = if (fila.esNueva) "Agregar sede" else "Editar sede",
        error = errorDeFila(errores, fila),
        onListo = onListo,
        onCerrar = onCerrar,
        nota = "Se guarda con el botón del instituto.",
    ) {
        CampoTexto(
            etiqueta = "Dirección",
            valor = fila.direccion,
            onValor = { onCambiar(fila.copy(direccion = it)) },
            error = errores["direccion"],
            opcionesTeclado = FRASES,
            modifier = Modifier.fillMaxWidth(),
        )
        CampoSeleccion(
            etiqueta = "Localidad",
            opciones = localidades,
            elegida = fila.localidad,
            onElegir = { onCambiar(fila.copy(localidad = it)) },
            error = errores["localidad"],
            buscador = true,
            modifier = Modifier.fillMaxWidth(),
        )
        // Teclado de texto: el numérico de algunos teléfonos no trae el «-».
        CampoTexto(
            etiqueta = "Latitud",
            valor = fila.lat,
            onValor = { onCambiar(fila.copy(lat = it)) },
            placeholder = "Ej.: -34.603722",
            error = errores["lat"],
            opcionesTeclado = KeyboardOptions(imeAction = ImeAction.Next),
            modifier = Modifier.fillMaxWidth(),
        )
        CampoTexto(
            etiqueta = "Longitud",
            valor = fila.lng,
            onValor = { onCambiar(fila.copy(lng = it)) },
            placeholder = "Ej.: -58.381592",
            error = errores["lng"],
            opcionesTeclado = KeyboardOptions(imeAction = ImeAction.Next),
            modifier = Modifier.fillMaxWidth(),
        )
        CampoTexto(
            etiqueta = "CUE-anexo",
            valor = fila.cueanexo,
            onValor = { onCambiar(fila.copy(cueanexo = it)) },
            placeholder = "CUE (7 dígitos) + anexo (2 dígitos)",
            error = errores["cueanexo"],
            opcionesTeclado = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Done),
            modifier = Modifier.fillMaxWidth(),
        )
    }
}
