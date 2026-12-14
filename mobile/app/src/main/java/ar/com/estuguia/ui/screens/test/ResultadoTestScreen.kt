package ar.com.estuguia.ui.screens.test

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material.icons.automirrored.outlined.DirectionsWalk
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.BarChart
import androidx.compose.material.icons.outlined.Business
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.History
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material.icons.outlined.Replay
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.StarOutline
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.AreaAfin
import ar.com.estuguia.data.model.CarreraRecomendada
import ar.com.estuguia.data.model.Dimension
import ar.com.estuguia.data.model.Resultado
import ar.com.estuguia.data.model.ResultadoTest
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.DegradePrincipal
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.FormaBoton
import ar.com.estuguia.ui.componentes.FormaCaja
import ar.com.estuguia.ui.componentes.FormaTarjeta
import ar.com.estuguia.ui.componentes.LocalMensajero
import ar.com.estuguia.ui.componentes.NoEncontrada
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.componentes.TarjetaOrientacion
import ar.com.estuguia.ui.componentes.fondoCielo
import ar.com.estuguia.ui.formato.fechaDosDigitos
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.screens.fichas.Carga
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.PlusJakartaSans

private val FormaHero = RoundedCornerShape(32.dp)
private val DegradeHorizontal = Brush.horizontalGradient(listOf(EstuColores.Brand600, EstuColores.Indigo600))

/** Resultado del test (`web/test_resultado.html`). */
@Composable
fun ResultadoTestScreen(viewModel: ResultadoTestViewModel = viewModel(factory = ResultadoTestViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val navegacion = LocalNavegacion.current
    val mensajero = LocalMensajero.current

    LaunchedEffect(viewModel) { viewModel.avisos.collect { mensajero.mostrar(it.texto, it.tipo) } }

    when (val carga = estado.carga) {
        Carga.Cargando -> CargandoPantalla()
        Carga.Error -> ErrorCarga(onReintentar = viewModel::cargar)
        Carga.NoEncontrada -> NoEncontrada("No encontramos ese resultado.", onVolver = navegacion::repetirTest)
        is Carga.Lista -> PantallaResultado(carga.dato, estado.regenerando, navegacion, viewModel::regenerar)
    }
}

@Composable
private fun PantallaResultado(test: ResultadoTest, regenerando: Boolean, navegacion: Navegacion, onRegenerar: () -> Unit) {
    val resultado = test.resultado
    Column(
        Modifier
            .fillMaxSize()
            .background(EstuColores.Slate50)
            .verticalScroll(rememberScrollState()),
    ) {
        Column(Modifier.fillMaxWidth().fondoCielo().padding(start = 16.dp, end = 16.dp, top = 40.dp, bottom = 32.dp)) {
            Hero(test)
            if (test.puedeRegenerar) {
                Box(Modifier.fillMaxWidth().padding(top = 12.dp), contentAlignment = Alignment.CenterEnd) {
                    if (test.iaRestantes > 0) {
                        BotonRegenerar(regenerando, onRegenerar)
                    } else {
                        Text(
                            "Mañana vas a poder regenerar el análisis con IA.",
                            style = estilo(12),
                            color = EstuColores.Slate500,
                        )
                    }
                }
            }
        }
        Column(
            Modifier.padding(start = 16.dp, end = 16.dp, bottom = 40.dp),
            verticalArrangement = Arrangement.spacedBy(24.dp),
        ) {
            Dimensiones(resultado.dimensiones)
            Fortalezas(resultado.fortalezas)
            Areas(resultado, navegacion)
            Carreras(resultado, navegacion)
            if (resultado.proximosPasos.isNotEmpty()) ProximosPasos(resultado.proximosPasos)
            TarjetaOrientacion(test.whatsappOrientacion)
            AvisoFinal(resultado.esIa)
            Acciones(test, navegacion)
        }
        PiePagina()
    }
}

// ---------------------------------------------------------------------
// Encabezado con degradé y radar
// ---------------------------------------------------------------------
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Hero(test: ResultadoTest) {
    val resultado = test.resultado
    val codigo = resultado.dimensiones.filter { it.destacada }
    Column(
        Modifier
            .fillMaxWidth()
            .shadow(24.dp, FormaHero, spotColor = EstuColores.Brand900.copy(alpha = 0.2f))
            .clip(FormaHero)
            .background(Brush.linearGradient(listOf(EstuColores.Brand600, EstuColores.Indigo600)))
            .drawBehind {
                // Los dos círculos difusos (`bg-white/10 blur-2xl`).
                val luz = Color.White.copy(alpha = 0.10f)
                drawCircle(
                    Brush.radialGradient(listOf(luz, Color.Transparent), Offset(size.width, 0f), 128.dp.toPx()),
                    radius = 128.dp.toPx(),
                    center = Offset(size.width, 0f),
                )
                drawCircle(
                    Brush.radialGradient(listOf(luz, Color.Transparent), Offset(56.dp.toPx(), size.height), 96.dp.toPx()),
                    radius = 96.dp.toPx(),
                    center = Offset(56.dp.toPx(), size.height),
                )
            }
            .padding(24.dp),
    ) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            PildoraHero("Tu perfil RIASEC" + fechaDosDigitos(test.fecha).let { if (it.isEmpty()) "" else " · $it" })
            if (resultado.esIa) PildoraHero("Devolución con IA", Icons.Outlined.AutoAwesome)
        }
        Row(
            Modifier.padding(top = 20.dp).semantics { contentDescription = "Código ${resultado.codigo}" },
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            codigo.forEach { d ->
                Box(
                    Modifier
                        .size(56.dp)
                        .shadow(10.dp, FormaCaja, spotColor = EstuColores.Brand900.copy(alpha = 0.2f))
                        .background(Color.White, FormaCaja),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(d.letra, style = estiloDisplay(30), color = EstuColores.Indigo600)
                }
            }
        }
        Text(
            codigo.joinToString(" · ") { it.nombre },
            style = estilo(14),
            color = Color.White.copy(alpha = 0.8f),
            modifier = Modifier.padding(top = 12.dp),
        )
        Text(
            resultado.titulo,
            style = estiloDisplay(24).copy(lineHeight = 30.sp),
            color = Color.White,
            modifier = Modifier.padding(top = 16.dp),
        )
        Text(
            resultado.resumen,
            style = estilo(16, alto = 1.625f),
            color = Color.White.copy(alpha = 0.9f),
            modifier = Modifier.padding(top = 12.dp),
        )
        Radar(
            resultado,
            Modifier
                .padding(top = 32.dp)
                .widthIn(max = 280.dp)
                .fillMaxWidth()
                .aspectRatio(1f)
                .align(Alignment.CenterHorizontally),
        )
    }
}

@Composable
private fun PildoraHero(texto: String, icono: ImageVector? = null) {
    Row(
        Modifier
            .background(Color.White.copy(alpha = 0.15f), CircleShape)
            .border(1.dp, Color.White.copy(alpha = 0.2f), CircleShape)
            .padding(horizontal = 12.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        if (icono != null) Icon(icono, null, tint = Color.White, modifier = Modifier.size(14.dp))
        Text(texto, style = estilo(11, FontWeight.SemiBold), color = Color.White)
    }
}

/** El SVG `viewBox="0 0 240 240"` de la web, dibujado en un Canvas. */
@Composable
private fun Radar(resultado: Resultado, modifier: Modifier) {
    val medidor = rememberTextMeasurer()
    val destacadas = resultado.codigo.toSet().map { it.toString() }
    Canvas(modifier.semantics { contentDescription = "Gráfico de tus 6 dimensiones RIASEC" }) {
        val escala = size.minDimension / 240f
        fun punto(p: Pair<Double, Double>) = Offset(p.first.toFloat() * escala, p.second.toFloat() * escala)
        fun poligono(puntos: List<Pair<Double, Double>>) = Path().apply {
            puntos.forEachIndexed { i, p -> if (i == 0) moveTo(punto(p).x, punto(p).y) else lineTo(punto(p).x, punto(p).y) }
            close()
        }
        val centro = Offset(120f * escala, 120f * escala)
        for (n in listOf(0.25, 0.5, 0.75, 1.0)) {
            drawPath(
                poligono(List(6) { puntoRadar(it, n) }),
                Color.White.copy(alpha = 0.25f),
                style = Stroke(1f * escala),
            )
        }
        for (i in 0 until 6) {
            drawLine(Color.White.copy(alpha = 0.2f), centro, punto(puntoRadar(i, 1.0)), strokeWidth = 1f * escala)
        }
        val perfil = poligono(poligonoPerfil(resultado.puntajes))
        drawPath(perfil, Color.White.copy(alpha = 0.35f))
        drawPath(perfil, Color.White, style = Stroke(2f * escala, join = StrokeJoin.Round))
        ORDEN_RIASEC.forEachIndexed { i, letra ->
            val destacada = letra in destacadas
            val medida = medidor.measure(
                letra,
                TextStyle(
                    fontFamily = PlusJakartaSans,
                    fontWeight = FontWeight.ExtraBold,
                    fontSize = ((if (destacada) 17f else 13f) * escala).toDp().toSp(),
                    color = if (destacada) Color.White else Color.White.copy(alpha = 0.65f),
                ),
            )
            val posicion = punto(puntoRadar(i, 1.2))
            drawText(
                medida,
                topLeft = Offset(posicion.x - medida.size.width / 2f, posicion.y - medida.size.height / 2f),
            )
        }
    }
}

@Composable
private fun BotonRegenerar(regenerando: Boolean, onRegenerar: () -> Unit) {
    Surface(
        onClick = onRegenerar,
        enabled = !regenerando,
        shape = CircleShape,
        color = Color.White.copy(alpha = 0.8f),
        contentColor = EstuColores.Indigo600,
        border = BorderStroke(1.dp, Color.White),
        modifier = Modifier.alpha(if (regenerando) 0.6f else 1f),
    ) {
        Row(
            Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            if (regenerando) {
                CircularProgressIndicator(Modifier.size(14.dp), color = EstuColores.Indigo600, strokeWidth = 2.dp)
            } else {
                Icon(Icons.Outlined.AutoAwesome, null, modifier = Modifier.size(14.dp))
            }
            Text(
                if (regenerando) "Generando análisis…" else "Regenerar análisis con IA",
                style = estilo(12, FontWeight.SemiBold),
            )
        }
    }
}

// ---------------------------------------------------------------------
// Secciones
// ---------------------------------------------------------------------
@Composable
private fun Seccion(contenido: @Composable ColumnScope.() -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .shadow(10.dp, FormaTarjeta, spotColor = EstuColores.Indigo600.copy(alpha = 0.08f))
            .background(Color.White, FormaTarjeta)
            .border(1.dp, Color.White, FormaTarjeta)
            .padding(24.dp),
        content = contenido,
    )
}

@Composable
private fun TituloSeccion(icono: ImageVector, fondo: Color, tinte: Color, texto: String) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Box(Modifier.size(36.dp).background(fondo, FormaBoton), contentAlignment = Alignment.Center) {
            Icon(icono, null, tint = tinte, modifier = Modifier.size(16.dp))
        }
        Text(texto, style = estiloDisplay(18, FontWeight.Bold), color = EstuColores.Slate900)
    }
}

@Composable
private fun Dimensiones(dimensiones: List<Dimension>) {
    Seccion {
        TituloSeccion(Icons.Outlined.BarChart, EstuColores.Brand50, EstuColores.Brand600, "Tus 6 dimensiones")
        Column(Modifier.padding(top = 24.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
            dimensiones.forEach { d -> FilaDimension(d) }
        }
    }
}

@Composable
private fun FilaDimension(d: Dimension) {
    val colores = coloresDimension(d.letra)
    Column {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(Modifier.size(36.dp).background(colores.fondo, FormaBoton), contentAlignment = Alignment.Center) {
                Text(d.letra, style = estiloDisplay(16), color = colores.texto)
            }
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.Bottom) {
                    Text(
                        buildAnnotatedString {
                            append(d.nombre)
                            if (d.destacada) {
                                withStyle(
                                    SpanStyle(
                                        fontSize = 10.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = EstuColores.Indigo600,
                                        letterSpacing = 0.5.sp,
                                    ),
                                ) { append("  TU PERFIL") }
                            }
                        },
                        style = estilo(14, FontWeight.SemiBold),
                        color = if (d.destacada) EstuColores.Slate900 else EstuColores.Slate600,
                        modifier = Modifier.weight(1f),
                    )
                    Text("${d.puntaje}%", style = estilo(14, FontWeight.Bold), color = EstuColores.Slate700)
                }
                Box(
                    Modifier
                        .padding(top = 6.dp)
                        .fillMaxWidth()
                        .height(10.dp)
                        .background(EstuColores.Slate100, CircleShape),
                ) {
                    Box(
                        Modifier
                            .fillMaxHeight()
                            .fillMaxWidth(d.puntaje.coerceIn(0, 100) / 100f)
                            .alpha(if (d.destacada) 1f else 0.6f)
                            .background(colores.barra, CircleShape),
                    )
                }
            }
        }
        Text(
            conMayuscula(d.leGusta),
            style = estilo(11),
            color = EstuColores.Slate500,
            modifier = Modifier.padding(start = 48.dp, top = 6.dp),
        )
    }
}

@Composable
private fun Fortalezas(fortalezas: List<String>) {
    Seccion {
        TituloSeccion(Icons.Outlined.StarOutline, EstuColores.Amber50, EstuColores.Amber500, "Tus fortalezas")
        Column(Modifier.padding(top = 20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            fortalezas.forEach { fortaleza ->
                Row(
                    Modifier
                        .fillMaxWidth()
                        .background(EstuColores.Slate50, FormaCaja)
                        .border(1.dp, EstuColores.Slate100, FormaCaja)
                        .padding(12.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Icon(
                        Icons.Outlined.Check,
                        null,
                        tint = EstuColores.Emerald500,
                        modifier = Modifier.padding(top = 2.dp).size(16.dp),
                    )
                    Text(fortaleza, style = estilo(14), color = EstuColores.Slate700)
                }
            }
        }
    }
}

@Composable
private fun Areas(resultado: Resultado, navegacion: Navegacion) {
    Seccion {
        TituloSeccion(Icons.Outlined.Explore, EstuColores.Indigo50, EstuColores.Indigo600, "Áreas afines")
        Column(Modifier.padding(top = 20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            resultado.areas.forEachIndexed { indice, area ->
                TarjetaArea(indice, area) {
                    val enlace = enlaceBuscar(area.areaId, resultado.turno, resultado.modalidad)
                    navegacion.buscar(area = enlace.area, turno = enlace.turno, modalidad = enlace.modalidad)
                }
            }
        }
    }
}

@Composable
private fun TarjetaArea(indice: Int, area: AreaAfin, onVerCarreras: () -> Unit) {
    val primera = indice == 0
    Column(
        Modifier
            .fillMaxWidth()
            .background(if (primera) EstuColores.Indigo50.copy(alpha = 0.6f) else EstuColores.Slate50, FormaCaja)
            .border(1.dp, if (primera) EstuColores.Indigo100 else EstuColores.Slate100, FormaCaja)
            .padding(16.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Box(
                Modifier
                    .size(28.dp)
                    .background(if (primera) EstuColores.Indigo600 else Color.White, RoundedCornerShape(8.dp))
                    .then(
                        if (primera) Modifier else Modifier.border(1.dp, EstuColores.Slate200, RoundedCornerShape(8.dp)),
                    ),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    "${indice + 1}",
                    style = estilo(12, FontWeight.Bold),
                    color = if (primera) Color.White else EstuColores.Slate600,
                )
            }
            Text(
                area.nombre,
                style = estilo(16, FontWeight.SemiBold),
                color = EstuColores.Slate900,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            Text("${area.afinidad}% afín", style = estilo(12, FontWeight.Bold), color = EstuColores.Indigo600)
        }
        Box(
            Modifier
                .padding(top = 8.dp)
                .fillMaxWidth()
                .height(6.dp)
                .background(Color.White, CircleShape),
        ) {
            Box(
                Modifier
                    .fillMaxHeight()
                    .fillMaxWidth(area.afinidad.coerceIn(0, 100) / 100f)
                    .background(DegradeHorizontal, CircleShape),
            )
        }
        Text(area.porQue, style = estilo(14), color = EstuColores.Slate600, modifier = Modifier.padding(top = 10.dp))
        Row(
            Modifier.padding(top = 8.dp).clickable(onClick = onVerCarreras),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            Text("Ver carreras del área", style = estilo(12, FontWeight.SemiBold), color = EstuColores.Brand600)
            Icon(
                Icons.AutoMirrored.Outlined.ArrowForward,
                null,
                tint = EstuColores.Brand600,
                modifier = Modifier.size(14.dp),
            )
        }
    }
}

@Composable
private fun Carreras(resultado: Resultado, navegacion: Navegacion) {
    Seccion {
        TituloSeccion(Icons.Outlined.School, EstuColores.Emerald50, EstuColores.Emerald600, "Carreras recomendadas")
        Text(
            "De nuestro catálogo de CABA y GBA, en orden de afinidad.",
            style = estilo(11),
            color = EstuColores.Slate400,
            modifier = Modifier.padding(top = 8.dp),
        )
        if (resultado.carreras.isEmpty()) {
            Text(
                "Todavía no tenemos carreras cargadas para estas áreas. Explorá el buscador para ver toda la oferta.",
                style = estilo(14),
                color = EstuColores.Slate500,
                modifier = Modifier
                    .padding(top = 20.dp)
                    .fillMaxWidth()
                    .background(EstuColores.Slate50, FormaCaja)
                    .border(1.dp, EstuColores.Slate100, FormaCaja)
                    .padding(16.dp),
            )
        } else {
            Column(Modifier.padding(top = 20.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                resultado.carreras.forEachIndexed { indice, item ->
                    TarjetaCarrera(indice, item, resultado, navegacion)
                }
            }
            Text(
                "\"En revisión\": la carrera está en nuestro catálogo, pero todavía verificamos sus datos con la " +
                    "fuente oficial. Confirmá modalidad, turnos y fechas con el instituto.",
                style = estilo(11),
                color = EstuColores.Slate400,
                modifier = Modifier.padding(top = 16.dp),
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TarjetaCarrera(indice: Int, item: CarreraRecomendada, resultado: Resultado, navegacion: Navegacion) {
    Column(
        Modifier
            .fillMaxWidth()
            .background(EstuColores.Slate50.copy(alpha = 0.6f), FormaCaja)
            .border(1.dp, EstuColores.Slate100, FormaCaja)
            .padding(20.dp),
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(
                Modifier
                    .size(32.dp)
                    .background(Color.White, FormaBoton)
                    .border(1.dp, EstuColores.Slate200, FormaBoton),
                contentAlignment = Alignment.Center,
            ) {
                Text("${indice + 1}", style = estilo(12, FontWeight.Bold), color = EstuColores.Slate600)
            }
            Column(Modifier.weight(1f)) {
                Text(
                    item.carrera.nombre,
                    style = estilo(16, FontWeight.SemiBold, 1.375f),
                    color = EstuColores.Slate900,
                )
                Row(
                    Modifier.padding(top = 2.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Icon(Icons.Outlined.Business, null, tint = EstuColores.Slate500, modifier = Modifier.size(14.dp))
                    Text(
                        item.carrera.instituto.nombre,
                        style = estilo(12),
                        color = EstuColores.Slate500,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
        FlowRow(
            Modifier.padding(top = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            if (item.area.isNotBlank()) {
                ChipCarrera(item.area, EstuColores.Indigo50, EstuColores.Indigo600)
            }
            ChipCarrera(
                item.modalidades.joinToString(", ").ifEmpty { "Modalidad a confirmar" },
                Color.White,
                EstuColores.Slate600,
                Icons.Outlined.Place,
                borde = true,
            )
            ChipCarrera(
                item.turnos.joinToString(", ").ifEmpty { "Turno a confirmar" },
                Color.White,
                EstuColores.Slate600,
                Icons.Outlined.Schedule,
                borde = true,
            )
            if (!item.publicada) {
                ChipCarrera("En revisión", EstuColores.Slate200.copy(alpha = 0.7f), EstuColores.Slate600)
            }
        }
        Text(item.motivo, style = estilo(14), color = EstuColores.Slate600, modifier = Modifier.padding(top = 12.dp))
        FlowRow(
            Modifier.padding(top = 16.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            if (item.publicada) {
                Row(
                    Modifier
                        .shadow(6.dp, CircleShape, spotColor = EstuColores.Brand600)
                        .background(DegradePrincipal, CircleShape)
                        .clickable { navegacion.fichaCarrera(item.carrera.id) }
                        .padding(horizontal = 16.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text("Ver ficha", style = estilo(12, FontWeight.SemiBold), color = Color.White)
                    Icon(Icons.AutoMirrored.Outlined.ArrowForward, null, tint = Color.White, modifier = Modifier.size(14.dp))
                }
            }
            Row(
                Modifier
                    .background(Color.White, CircleShape)
                    .border(1.dp, EstuColores.Slate200, CircleShape)
                    .clickable {
                        val enlace = enlaceBuscar(item.areaId, resultado.turno, resultado.modalidad)
                        navegacion.buscar(area = enlace.area, turno = enlace.turno, modalidad = enlace.modalidad)
                    }
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Icon(Icons.Outlined.Search, null, tint = EstuColores.Slate700, modifier = Modifier.size(14.dp))
                Text("Buscar similares", style = estilo(12, FontWeight.SemiBold), color = EstuColores.Slate700)
            }
        }
    }
}

@Composable
private fun ChipCarrera(
    texto: String,
    fondo: Color,
    color: Color,
    icono: ImageVector? = null,
    borde: Boolean = false,
) {
    Row(
        Modifier
            .background(fondo, CircleShape)
            .then(if (borde) Modifier.border(1.dp, EstuColores.Slate200, CircleShape) else Modifier)
            .padding(horizontal = 10.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        if (icono != null) Icon(icono, null, tint = color, modifier = Modifier.size(12.dp))
        Text(texto, style = estilo(11, FontWeight.SemiBold), color = color)
    }
}

@Composable
private fun ProximosPasos(pasos: List<String>) {
    Seccion {
        TituloSeccion(
            Icons.AutoMirrored.Outlined.DirectionsWalk,
            EstuColores.Brand50,
            EstuColores.Brand600,
            "Próximos pasos",
        )
        Column(Modifier.padding(top = 20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            pasos.forEachIndexed { indice, paso ->
                Column(
                    Modifier
                        .fillMaxWidth()
                        .background(EstuColores.Slate50, FormaCaja)
                        .border(1.dp, EstuColores.Slate100, FormaCaja)
                        .padding(16.dp),
                ) {
                    Box(
                        Modifier.size(28.dp).background(EstuColores.Brand600, RoundedCornerShape(8.dp)),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("${indice + 1}", style = estilo(12, FontWeight.Bold), color = Color.White)
                    }
                    Text(paso, style = estilo(14), color = EstuColores.Slate700, modifier = Modifier.padding(top = 8.dp))
                }
            }
        }
    }
}

@Composable
private fun AvisoFinal(esIa: Boolean) {
    Row(
        Modifier
            .fillMaxWidth()
            .background(Color.White, FormaCaja)
            .border(1.dp, EstuColores.Slate200.copy(alpha = 0.6f), FormaCaja)
            .padding(16.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(
            Icons.Outlined.VerifiedUser,
            null,
            tint = EstuColores.Slate400,
            modifier = Modifier.padding(top = 2.dp).size(16.dp),
        )
        Text(
            buildAnnotatedString {
                withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append("Es una orientación inicial.") }
                append(" El puntaje surge de reglas fijas RIASEC")
                if (esIa) {
                    append(
                        " y el texto lo redactó una IA a partir de tu puntaje y de lo que escribiste, sin " +
                            "modificarlo",
                    )
                }
                append(
                    ". No reemplaza la consulta con un/a orientador/a vocacional. Verificá planes, costos y " +
                        "fechas directamente con cada instituto.",
                )
            },
            style = estilo(11, alto = 1.375f),
            color = EstuColores.Slate500,
        )
    }
}

@Composable
private fun Acciones(test: ResultadoTest, navegacion: Navegacion) {
    val resultado = test.resultado
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        BotonPrincipal(
            texto = "Explorar carreras afines",
            onClick = {
                val enlace = enlaceBuscar(resultado.areas.firstOrNull()?.areaId, resultado.turno, resultado.modalidad)
                navegacion.buscar(area = enlace.area, turno = enlace.turno, modalidad = enlace.modalidad)
            },
            modifier = Modifier.fillMaxWidth(),
        )
        BotonBlanco("Repetir test", Icons.Outlined.Replay, navegacion::repetirTest)
        if (test.guardado) BotonBlanco("Ver mi historial", Icons.Outlined.History, navegacion::perfil)
        if (!test.guardado) {
            Text(
                buildAnnotatedString {
                    withStyle(SpanStyle(fontWeight = FontWeight.SemiBold, color = EstuColores.Brand600)) {
                        append("Ingresá o creá tu cuenta")
                    }
                    append(" para guardar tus resultados en tu perfil.")
                },
                style = estilo(12),
                color = EstuColores.Slate500,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth().clickable { navegacion.ingresar() },
            )
        }
    }
}

@Composable
private fun BotonBlanco(texto: String, icono: ImageVector, onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        shape = CircleShape,
        color = Color.White,
        contentColor = EstuColores.Slate700,
        border = BorderStroke(1.dp, EstuColores.Slate200),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            Modifier.padding(vertical = 14.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(icono, null, modifier = Modifier.size(16.dp))
            Text(texto, style = estilo(16, FontWeight.SemiBold))
        }
    }
}
