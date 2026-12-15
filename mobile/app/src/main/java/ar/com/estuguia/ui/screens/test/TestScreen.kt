package ar.com.estuguia.ui.screens.test

import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.Checklist
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.Cuestionario
import ar.com.estuguia.data.model.OpcionEscala
import ar.com.estuguia.data.model.OpcionTest
import ar.com.estuguia.data.model.Pregunta
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.FormaBoton
import ar.com.estuguia.ui.componentes.FormaCaja
import ar.com.estuguia.ui.componentes.FormaTarjeta
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.componentes.TarjetaOrientacion
import ar.com.estuguia.ui.componentes.fondoCielo
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.screens.fichas.Carga
import ar.com.estuguia.ui.theme.EstuColores
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Degradé de las opciones elegidas y de la barra (`from-brand-600 to-indigoSoft-600`). */
private val DegradeHorizontal = Brush.horizontalGradient(listOf(EstuColores.Brand600, EstuColores.Indigo600))

/**
 * Test vocacional RIASEC (`web/test_vocacional.html` + `test.js`):
 * presentación → bloques de 4 preguntas → "Contanos un poco de vos" →
 * "Analizando tu perfil…" → resultado.
 */
@Composable
fun TestScreen(viewModel: TestViewModel = viewModel(factory = TestViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    val mensajero = LocalMensajero.current

    LaunchedEffect(viewModel) {
        viewModel.eventos.collect { evento ->
            when (evento) {
                is EventoTest.VerResultado -> navegacion.resultadoTest(evento.id)
                is EventoTest.Mostrar -> mensajero.mostrar(evento.aviso.texto, evento.aviso.tipo)
            }
        }
    }
    // "Atrás" del teléfono: al bloque anterior (en el primero, a la presentación).
    BackHandler(enabled = estado.paso != PRESENTACION && !estado.analizando) {
        if (estado.paso == 0) viewModel.irA(PRESENTACION) else viewModel.anterior()
    }

    when (val carga = estado.carga) {
        Carga.Cargando -> CargandoPantalla()
        Carga.Error, Carga.NoEncontrada -> ErrorCarga(onReintentar = viewModel::cargar)
        is Carga.Lista -> Box(Modifier.fillMaxSize().fondoCielo()) {
            when {
                estado.analizando -> Analizando()
                estado.paso == PRESENTACION -> Presentacion(carga.dato, estado, navegacion, viewModel::comenzar)
                else -> Preguntas(carga.dato, estado, viewModel)
            }
        }
    }
}

// ---------------------------------------------------------------------
// Presentación
// ---------------------------------------------------------------------
@Composable
private fun Presentacion(
    cuestionario: Cuestionario,
    estado: TestUiState,
    navegacion: Navegacion,
    onComenzar: () -> Unit,
) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        Column(
            Modifier.padding(start = 16.dp, end = 16.dp, top = 40.dp, bottom = 28.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp),
        ) {
            Column(
                Modifier
                    .fillMaxWidth()
                    .shadow(20.dp, FormaTarjeta, spotColor = EstuColores.Brand900.copy(alpha = 0.10f))
                    .background(Color.White, FormaTarjeta)
                    .border(1.dp, Color.White, FormaTarjeta)
                    .padding(24.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Box(
                    Modifier.size(64.dp).background(EstuColores.Indigo50, FormaCaja),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Outlined.Explore, null, tint = EstuColores.Indigo600, modifier = Modifier.size(32.dp))
                }
                Text(
                    "TEST VOCACIONAL RIASEC",
                    style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                    color = EstuColores.Indigo600,
                    modifier = Modifier.padding(top = 20.dp),
                )
                Text(
                    "Descubrí qué áreas van con vos",
                    style = estiloDisplay(30).copy(letterSpacing = (-0.5).sp),
                    color = EstuColores.Slate900,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 4.dp),
                )
                Text(
                    buildAnnotatedString {
                        append("Son ")
                        withStyle(SpanStyle(fontWeight = FontWeight.Bold, color = EstuColores.Slate800)) {
                            append("${cuestionario.total} actividades")
                        }
                        append(
                            " en ${cuestionario.bloques.size} bloques cortos y 3 preguntas sobre vos. " +
                                "Te lleva unos 5 minutos.",
                        )
                    },
                    style = estilo(16),
                    color = EstuColores.Slate600,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 12.dp),
                )
                Column(Modifier.padding(top = 24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    PasoIntro(
                        Icons.Outlined.Checklist, EstuColores.Brand50, EstuColores.Brand600,
                        "Cuestionario.", "Puntaje con reglas fijas: a iguales respuestas, igual resultado.",
                    )
                    PasoIntro(
                        Icons.Outlined.ChatBubbleOutline, EstuColores.Indigo50, EstuColores.Indigo600,
                        "Contanos de vos.", "Qué te gusta, qué evitás y cómo querés cursar.",
                    )
                    PasoIntro(
                        Icons.Outlined.AutoAwesome, EstuColores.Emerald50, EstuColores.Emerald600,
                        "Devolución.", "Áreas afines y carreras reales de nuestro catálogo, explicadas con IA.",
                    )
                }
                Text(
                    buildAnnotatedString {
                        withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append("Es una orientación inicial.") }
                        append(
                            " El resultado no es un diagnóstico psicológico ni reemplaza el acompañamiento de " +
                                "un/a orientador/a vocacional. La IA redacta la devolución, pero no modifica tu puntaje.",
                        )
                    },
                    style = estilo(11, alto = 1.375f),
                    color = EstuColores.Amber800,
                    modifier = Modifier
                        .padding(top = 24.dp)
                        .fillMaxWidth()
                        .background(EstuColores.Amber50, FormaBoton)
                        .border(1.dp, EstuColores.Amber100, FormaBoton)
                        .padding(12.dp),
                )
                if (!navegacion.logueada) {
                    Text(
                        buildAnnotatedString {
                            withStyle(SpanStyle(fontWeight = FontWeight.SemiBold, color = EstuColores.Brand600)) {
                                append("Ingresá")
                            }
                            append(" si querés guardar tu resultado en tu perfil.")
                        },
                        style = estilo(12),
                        color = EstuColores.Slate500,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.padding(top = 16.dp).clickable { navegacion.ingresar() },
                    )
                    if (estado.hayUltimoResultado) {
                        Text(
                            "Ver tu último resultado",
                            style = estilo(12, FontWeight.SemiBold),
                            color = EstuColores.Brand600,
                            modifier = Modifier.padding(top = 8.dp).clickable { navegacion.resultadoTest(null) },
                        )
                    }
                }
                BotonPrincipal(
                    texto = "Comenzar test",
                    onClick = onComenzar,
                    modifier = Modifier.padding(top = 24.dp),
                )
            }
            TarjetaOrientacion(cuestionario.whatsappOrientacion, compacta = true)
        }
        PiePagina()
    }
}

@Composable
private fun PasoIntro(
    icono: androidx.compose.ui.graphics.vector.ImageVector,
    fondo: Color,
    tinte: Color,
    titulo: String,
    texto: String,
) {
    Column(
        Modifier
            .fillMaxWidth()
            .background(EstuColores.Slate50, FormaCaja)
            .border(1.dp, EstuColores.Slate100, FormaCaja)
            .padding(16.dp),
    ) {
        Box(Modifier.size(32.dp).background(fondo, FormaBoton), contentAlignment = Alignment.Center) {
            Icon(icono, null, tint = tinte, modifier = Modifier.size(16.dp))
        }
        Text(
            buildAnnotatedString {
                withStyle(SpanStyle(fontWeight = FontWeight.Bold, color = EstuColores.Slate800)) { append(titulo) }
                append(" $texto")
            },
            style = estilo(12),
            color = EstuColores.Slate600,
            modifier = Modifier.padding(top = 8.dp),
        )
    }
}

// ---------------------------------------------------------------------
// Bloques de preguntas y "Contanos un poco de vos"
// ---------------------------------------------------------------------
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun Preguntas(cuestionario: Cuestionario, estado: TestUiState, viewModel: TestViewModel) {
    val bloques = cuestionario.bloques
    val paso = estado.paso
    val scroll = rememberScrollState()
    val alcance = rememberCoroutineScope()
    val navegacionAbajo = remember { BringIntoViewRequester() }
    val tarjetas = remember(cuestionario) { List(cuestionario.total) { BringIntoViewRequester() } }

    LaunchedEffect(paso) { scroll.animateScrollTo(0) }

    Column(Modifier.fillMaxSize()) {
        BarraProgreso(cuestionario, estado)
        Column(Modifier.fillMaxSize().verticalScroll(scroll)) {
            Column(
                Modifier.padding(start = 16.dp, end = 16.dp, top = 20.dp, bottom = 28.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                val bloque = bloques.getOrNull(paso)
                if (bloque != null) {
                    Column(Modifier.padding(horizontal = 4.dp)) {
                        Text(
                            "BLOQUE ${paso + 1} DE ${bloques.size}",
                            style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                            color = EstuColores.Indigo600,
                        )
                        Text("¿Cuánto te gustaría…?", style = estiloDisplay(24), color = EstuColores.Slate900)
                    }
                    bloque.forEach { pregunta ->
                        TarjetaPregunta(
                            pregunta = pregunta,
                            valor = estado.respuestas.getOrElse(pregunta.indice) { 0 },
                            escala = cuestionario.escala,
                            modifier = Modifier.bringIntoViewRequester(tarjetas[pregunta.indice]),
                        ) { valor ->
                            viewModel.responder(pregunta.indice, valor)
                            // Como `test.js`: baja a la próxima sin responder o a los botones.
                            val nuevas = estado.respuestas.toMutableList().also { it[pregunta.indice] = valor }
                            val siguiente = siguienteSinResponder(bloque, nuevas)
                            alcance.launch {
                                delay(150)
                                (siguiente?.let { tarjetas[it] } ?: navegacionAbajo).bringIntoView()
                            }
                        }
                    }
                } else {
                    Contexto(cuestionario, estado, viewModel)
                }
                Botonera(
                    paso = paso,
                    ultimo = bloques.size,
                    pendientes = bloque?.let { pendientesDe(it, estado.respuestas) } ?: 0,
                    onAnterior = viewModel::anterior,
                    onSiguiente = viewModel::siguiente,
                    onEnviar = viewModel::enviar,
                    modifier = Modifier.padding(top = 4.dp).bringIntoViewRequester(navegacionAbajo),
                )
            }
            PiePagina()
        }
    }
}

/** Barra fija (`barra-vidrio`): paso, respondidas, porcentaje y puntos por bloque. */
@Composable
private fun BarraProgreso(cuestionario: Cuestionario, estado: TestUiState) {
    val cantidad = cuestionario.bloques.size
    val porcentaje = porcentajeProgreso(estado.respondidas, cuestionario.total, estado.paso >= cantidad)
    val ancho by animateFloatAsState(porcentaje / 100f, tween(500), label = "progreso")
    Column(
        Modifier
            .fillMaxWidth()
            .shadow(1.dp)
            .background(Color.White.copy(alpha = 0.92f))
            .padding(horizontal = 16.dp, vertical = 12.dp),
    ) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(textoPaso(estado.paso, cantidad), style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate600)
            Text(
                "${estado.respondidas}/${cuestionario.total} respondidas",
                style = estilo(12, FontWeight.SemiBold),
                color = EstuColores.Slate600,
            )
        }
        Box(
            Modifier
                .padding(top = 8.dp)
                .fillMaxWidth()
                .height(8.dp)
                .background(EstuColores.Slate200.copy(alpha = 0.7f), CircleShape)
                .semantics { contentDescription = "Progreso del test: $porcentaje %" },
        ) {
            Box(Modifier.fillMaxHeight().fillMaxWidth(ancho).background(DegradeHorizontal, CircleShape))
        }
        Row(Modifier.padding(top = 10.dp).fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            for (i in 0..cantidad) {
                val color = when {
                    i < estado.paso -> EstuColores.Indigo600
                    i == estado.paso -> EstuColores.Brand400
                    else -> EstuColores.Slate200
                }
                Box(Modifier.weight(1f).height(4.dp).background(color, CircleShape))
            }
        }
    }
}

@Composable
private fun TarjetaPregunta(
    pregunta: Pregunta,
    valor: Int,
    escala: List<OpcionEscala>,
    modifier: Modifier = Modifier,
    onElegir: (Int) -> Unit,
) {
    val respondida = valor != 0
    Column(
        modifier
            .fillMaxWidth()
            .shadow(10.dp, FormaTarjeta, spotColor = EstuColores.Indigo600.copy(alpha = 0.08f))
            .background(Color.White, FormaTarjeta)
            .border(2.dp, if (respondida) EstuColores.Indigo100 else Color.White, FormaTarjeta)
            .padding(20.dp),
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(
                Modifier
                    .size(32.dp)
                    .background(if (respondida) EstuColores.Indigo600 else EstuColores.Slate100, FormaBoton),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    "${pregunta.indice + 1}",
                    style = estilo(12, FontWeight.Bold),
                    color = if (respondida) Color.White else EstuColores.Slate500,
                )
            }
            Text(
                "${pregunta.texto}?",
                style = estilo(16, FontWeight.SemiBold, 1.375f),
                color = EstuColores.Slate900,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
        Row(Modifier.padding(top = 16.dp).fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            escala.forEach { opcion ->
                OpcionEscalaBoton(opcion, elegida = opcion.valor == valor, Modifier.weight(1f)) {
                    onElegir(opcion.valor)
                }
            }
        }
    }
}

/** Píldora de la escala: número grande y etiqueta (Nada … Mucho). */
@Composable
private fun OpcionEscalaBoton(opcion: OpcionEscala, elegida: Boolean, modifier: Modifier, onClick: () -> Unit) {
    Column(
        modifier
            .heightIn(min = 56.dp)
            .then(
                if (elegida) {
                    Modifier
                        .shadow(6.dp, FormaCaja, spotColor = EstuColores.Brand600.copy(alpha = 0.3f))
                        .background(Brush.linearGradient(listOf(EstuColores.Brand600, EstuColores.Indigo600)), FormaCaja)
                } else {
                    Modifier
                        .background(EstuColores.Slate50, FormaCaja)
                        .border(1.dp, EstuColores.Slate200, FormaCaja)
                },
            )
            .selectable(selected = elegida, role = Role.RadioButton, onClick = onClick),
        verticalArrangement = Arrangement.spacedBy(2.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        val color = if (elegida) Color.White else EstuColores.Slate600
        Text("${opcion.valor}", style = estiloDisplay(16).copy(lineHeight = 16.sp), color = color)
        // Son cinco por fila: con letra muy grande la etiqueta se cortaría,
        // así que crece hasta un 30 %.
        val tamanio = 10.sp * (1.3f / LocalDensity.current.fontScale).coerceAtMost(1f)
        Text(
            opcion.etiqueta,
            style = estilo(10, FontWeight.SemiBold).copy(fontSize = tamanio, lineHeight = tamanio),
            color = color,
            maxLines = 1,
        )
    }
}

@Composable
private fun Botonera(
    paso: Int,
    ultimo: Int,
    pendientes: Int,
    onAnterior: () -> Unit,
    onSiguiente: () -> Unit,
    onEnviar: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Surface(
            onClick = onAnterior,
            enabled = paso > 0,
            shape = CircleShape,
            color = Color.White.copy(alpha = 0.8f),
            contentColor = EstuColores.Slate600,
            border = BorderStroke(1.dp, Color.White),
            modifier = Modifier.alpha(if (paso > 0) 1f else 0f),
        ) {
            Row(
                Modifier.padding(horizontal = 20.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Icon(Icons.AutoMirrored.Outlined.ArrowBack, null, modifier = Modifier.size(16.dp))
                Text("Anterior", style = estilo(14, FontWeight.SemiBold))
            }
        }
        if (paso < ultimo) {
            BotonPrincipal(
                texto = "Siguiente",
                onClick = onSiguiente,
                habilitado = pendientes == 0,
                icono = Icons.AutoMirrored.Outlined.ArrowForward,
                modifier = Modifier.semantics { stateDescription = textoFaltan(pendientes) },
            )
        } else {
            BotonPrincipal(texto = "Ver resultado", onClick = onEnviar, icono = Icons.Outlined.AutoAwesome)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Contexto(cuestionario: Cuestionario, estado: TestUiState, viewModel: TestViewModel) {
    Column(
        Modifier
            .fillMaxWidth()
            .shadow(20.dp, FormaTarjeta, spotColor = EstuColores.Brand900.copy(alpha = 0.10f))
            .background(Color.White, FormaTarjeta)
            .border(1.dp, Color.White, FormaTarjeta)
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp),
    ) {
        Column {
            Text(
                "ÚLTIMO PASO · OPCIONAL",
                style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                color = EstuColores.Indigo600,
            )
            Text(
                "Contanos un poco de vos",
                style = estiloDisplay(24),
                color = EstuColores.Slate900,
                modifier = Modifier.padding(top = 4.dp),
            )
            Text(
                "Con esto la devolución se adapta a lo que buscás. No escribas datos personales como tu " +
                    "nombre, teléfono o correo.",
                style = estilo(14),
                color = EstuColores.Slate500,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
        Column {
            EtiquetaCampo("¿Qué te gusta hacer o qué te entusiasma?")
            CampoTexto(
                valor = estado.gusta,
                onCambio = viewModel::cambiarGusta,
                placeholder = "Ej.: me gusta armar cosas en la compu y ayudar a mis amigos cuando se les rompe algo.",
                lineas = 3,
            )
        }
        Column {
            EtiquetaCampo("¿Qué preferís evitar en una carrera o un trabajo?")
            CampoTexto(
                valor = estado.evitar,
                onCambio = viewModel::cambiarEvitar,
                placeholder = "Ej.: estar todo el día sentado/a o hablar en público.",
                lineas = 2,
            )
        }
        Column {
            EtiquetaCampo("¿Cómo te gustaría cursar?", abajo = 8.dp)
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                CampoTexto(
                    valor = estado.zona,
                    onCambio = viewModel::cambiarZona,
                    placeholder = "Zona o localidad (ej.: Morón, CABA)",
                    lineas = 1,
                    descripcion = "Zona o localidad",
                )
                GrupoChips("Turno", cuestionario.turnos, estado.turno, viewModel::elegirTurno)
                GrupoChips("Modalidad", cuestionario.modalidades, estado.modalidad, viewModel::elegirModalidad)
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(
                Icons.Outlined.AutoAwesome,
                null,
                tint = EstuColores.Indigo600,
                modifier = Modifier.padding(top = 2.dp).size(14.dp),
            )
            Text(
                if (cuestionario.iaRestantes > 0) {
                    "Te quedan ${cuestionario.iaRestantes} de ${cuestionario.limiteIa} devoluciones " +
                        "personalizadas con IA por hoy. A la IA solo le enviamos tu puntaje, lo que escribas " +
                        "acá y carreras de nuestro catálogo."
                } else {
                    "Hoy ya usaste tus ${cuestionario.limiteIa} análisis con IA: tu resultado se arma igual, " +
                        "con tu perfil y las carreras afines."
                },
                style = estilo(11),
                color = EstuColores.Slate400,
            )
        }
    }
}

@Composable
private fun EtiquetaCampo(texto: String, abajo: androidx.compose.ui.unit.Dp = 6.dp) {
    Text(
        texto.uppercase(),
        style = estilo(11, FontWeight.Bold).copy(letterSpacing = 0.55.sp),
        color = EstuColores.Slate500,
        modifier = Modifier.padding(bottom = abajo),
    )
}

/** Campo de la web: fondo slate-50 que pasa a blanco con borde azul al enfocarlo. */
@Composable
private fun CampoTexto(
    valor: String,
    onCambio: (String) -> Unit,
    placeholder: String,
    lineas: Int,
    descripcion: String? = null,
) {
    val interaccion = remember { MutableInteractionSource() }
    val enfocado by interaccion.collectIsFocusedAsState()
    val forma = RoundedCornerShape(16.dp)
    BasicTextField(
        value = valor,
        onValueChange = onCambio,
        textStyle = estilo(14).copy(color = EstuColores.Slate800),
        cursorBrush = SolidColor(EstuColores.Brand600),
        singleLine = lineas == 1,
        minLines = lineas,
        keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
        interactionSource = interaccion,
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 44.dp)
            .background(if (enfocado) Color.White else EstuColores.Slate50, forma)
            .border(1.dp, if (enfocado) EstuColores.Brand500 else EstuColores.Slate200, forma)
            .padding(horizontal = 16.dp, vertical = 12.dp)
            .then(if (descripcion != null) Modifier.semantics { contentDescription = descripcion } else Modifier),
        decorationBox = { campo ->
            Box {
                if (valor.isEmpty()) Text(placeholder, style = estilo(14), color = EstuColores.Slate400)
                campo()
            }
        },
    )
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun GrupoChips(titulo: String, opciones: List<OpcionTest>, elegido: String, onElegir: (String) -> Unit) {
    Column {
        Text(titulo, style = estilo(12), color = EstuColores.Slate500, modifier = Modifier.padding(bottom = 6.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            opciones.forEach { opcion ->
                val activo = opcion.valor == elegido
                Text(
                    opcion.etiqueta,
                    style = estilo(13, FontWeight.SemiBold),
                    color = if (activo) EstuColores.Indigo600 else EstuColores.Slate600,
                    maxLines = 1,
                    modifier = Modifier
                        .background(if (activo) EstuColores.Indigo50 else Color.White, CircleShape)
                        .border(1.dp, if (activo) EstuColores.Indigo100 else EstuColores.Slate200, CircleShape)
                        .selectable(selected = activo, role = Role.RadioButton) { onElegir(opcion.valor) }
                        .padding(horizontal = 15.dp, vertical = 7.dp),
                )
            }
        }
    }
}

// ---------------------------------------------------------------------
// "Analizando tu perfil…"
// ---------------------------------------------------------------------
@Composable
private fun Analizando() {
    var indice by remember { mutableIntStateOf(0) }
    LaunchedEffect(Unit) {
        while (indice < TEXTOS_CARGA.lastIndex) {
            delay(INTERVALO_CARGA_MS)
            indice++
        }
    }
    val giro = rememberInfiniteTransition(label = "giro")
    val angulo by giro.animateFloat(
        0f,
        360f,
        infiniteRepeatable(tween(1000, easing = LinearEasing), RepeatMode.Restart),
        label = "angulo",
    )
    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(start = 16.dp, end = 16.dp, top = 40.dp, bottom = 28.dp),
    ) {
        Column(
            Modifier
                .fillMaxWidth()
                .shadow(20.dp, FormaTarjeta, spotColor = EstuColores.Brand900.copy(alpha = 0.10f))
                .background(Color.White, FormaTarjeta)
                .border(1.dp, Color.White, FormaTarjeta)
                .padding(40.dp)
                .semantics { contentDescription = "Analizando tu perfil. ${TEXTOS_CARGA[indice]}" },
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(Modifier.size(80.dp), contentAlignment = Alignment.Center) {
                Canvas(Modifier.fillMaxSize()) {
                    val ancho = 4.dp.toPx()
                    drawCircle(EstuColores.Indigo100, radius = (size.minDimension - ancho) / 2, style = Stroke(ancho))
                }
                Canvas(Modifier.fillMaxSize().rotate(angulo)) {
                    val ancho = 4.dp.toPx()
                    drawArc(
                        EstuColores.Indigo600,
                        startAngle = -135f,
                        sweepAngle = 90f,
                        useCenter = false,
                        topLeft = androidx.compose.ui.geometry.Offset(ancho / 2, ancho / 2),
                        size = androidx.compose.ui.geometry.Size(size.width - ancho, size.height - ancho),
                        style = Stroke(ancho, cap = StrokeCap.Butt),
                    )
                }
                Icon(Icons.Outlined.AutoAwesome, null, tint = EstuColores.Indigo600, modifier = Modifier.size(32.dp))
            }
            Text(
                "Analizando tu perfil…",
                style = estiloDisplay(24),
                color = EstuColores.Slate900,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(top = 24.dp),
            )
            Text(
                TEXTOS_CARGA[indice],
                style = estilo(14),
                color = EstuColores.Slate500,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(top = 8.dp),
            )
            Text(
                "Puede tardar unos segundos.",
                style = estilo(11),
                color = EstuColores.Slate400,
                modifier = Modifier.padding(top = 24.dp),
            )
        }
    }
}
