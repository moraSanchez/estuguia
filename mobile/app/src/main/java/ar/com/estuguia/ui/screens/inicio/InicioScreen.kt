package ar.com.estuguia.ui.screens.inicio

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material.icons.automirrored.outlined.TrendingUp
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material.icons.outlined.Forum
import androidx.compose.material.icons.outlined.Handshake
import androidx.compose.material.icons.outlined.Layers
import androidx.compose.material.icons.outlined.LocalFireDepartment
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.NotificationsActive
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.CarreraBreve
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.Inicio
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.CargandoPantalla
import ar.com.estuguia.ui.componentes.DegradePrincipal
import ar.com.estuguia.ui.componentes.ErrorCarga
import ar.com.estuguia.ui.componentes.EtiquetaChica
import ar.com.estuguia.ui.componentes.EtiquetaGestion
import ar.com.estuguia.ui.componentes.FormaBoton
import ar.com.estuguia.ui.componentes.FormaCaja
import ar.com.estuguia.ui.componentes.FormaTarjeta
import ar.com.estuguia.ui.componentes.PiePagina
import ar.com.estuguia.ui.componentes.PuntoVerde
import ar.com.estuguia.ui.componentes.fondoCielo
import ar.com.estuguia.ui.formato.inicialesSugerencia
import ar.com.estuguia.ui.formato.numeroDecimal
import ar.com.estuguia.ui.formato.plural
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter
import ar.com.estuguia.ui.theme.PlusJakartaSans

/** Página de inicio (`web/inicio.html`). */
@Composable
fun InicioScreen(viewModel: InicioViewModel = viewModel(factory = InicioViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    val inicio = estado.inicio
    when {
        inicio != null -> InicioContenido(
            inicio = inicio,
            estado = estado,
            onTexto = viewModel::cambiarTexto,
            onCerrarSugerencias = viewModel::cerrarSugerencias,
        )
        estado.error -> ErrorCarga(onReintentar = viewModel::cargar)
        else -> CargandoPantalla()
    }
}

@Composable
private fun InicioContenido(
    inicio: Inicio,
    estado: InicioUiState,
    onTexto: (String) -> Unit,
    onCerrarSugerencias: () -> Unit,
) {
    val navegacion = LocalNavegacion.current
    Column(
        Modifier
            .fillMaxSize()
            .background(Color.White)
            .verticalScroll(rememberScrollState()),
    ) {
        Hero(inicio, estado, navegacion, onTexto, onCerrarSugerencias)
        Empatia(inicio.totalPublicadas)
        Funcionalidades(navegacion)
        Explorador(inicio, navegacion)
        PiePagina()
    }
}

// ---------------------------------------------------------------------
// Hero
// ---------------------------------------------------------------------

private fun estilo(tamanio: Int, peso: FontWeight = FontWeight.Normal, alto: Float = 1.5f) =
    TextStyle(fontFamily = Inter, fontWeight = peso, fontSize = tamanio.sp, lineHeight = (tamanio * alto).sp)

private fun estiloDisplay(tamanio: Int, peso: FontWeight = FontWeight.ExtraBold, alto: Float = 1.2f) =
    TextStyle(fontFamily = PlusJakartaSans, fontWeight = peso, fontSize = tamanio.sp, lineHeight = (tamanio * alto).sp)

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Hero(
    inicio: Inicio,
    estado: InicioUiState,
    navegacion: Navegacion,
    onTexto: (String) -> Unit,
    onCerrarSugerencias: () -> Unit,
) {
    val foco = LocalFocusManager.current
    val buscar = {
        foco.clearFocus()
        onCerrarSugerencias()
        navegacion.buscar(texto = estado.texto.trim())
    }
    Box(Modifier.fillMaxWidth().fondoCielo()) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 48.dp, bottom = 80.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Row(
                modifier = Modifier
                    .shadow(1.dp, CircleShape)
                    .background(Color.White.copy(alpha = 0.75f), CircleShape)
                    .border(1.dp, Color.White, CircleShape)
                    .padding(horizontal = 16.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Icon(Icons.Outlined.AutoAwesome, null, tint = EstuColores.Brand600, modifier = Modifier.size(16.dp))
                Text(
                    "Orientación vocacional y estudios terciarios en CABA y GBA · +18 años",
                    style = estilo(12, FontWeight.SemiBold),
                    color = EstuColores.Brand700,
                    textAlign = TextAlign.Center,
                )
            }
            Spacer(Modifier.height(24.dp))
            Text(
                buildAnnotatedString {
                    append("Encontrá tu carrera terciaria ideal en ")
                    withStyle(
                        SpanStyle(brush = Brush.linearGradient(listOf(EstuColores.Brand600, EstuColores.Indigo600))),
                    ) { append("un solo lugar") }
                },
                style = estiloDisplay(36, alto = 1.1f).copy(letterSpacing = (-0.9).sp),
                color = EstuColores.Slate900,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(20.dp))
            Text(
                "Centralizamos tecnicaturas superiores y profesorados con datos verificados, filtros reales " +
                    "por zona y turno, y un test vocacional para descubrir qué áreas van con vos.",
                style = estilo(16, alto = 1.625f),
                color = EstuColores.Slate600,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(36.dp))

            // Buscador con sugerencias (`#search-box-home` y `inicio.js`).
            Column(
                Modifier
                    .fillMaxWidth()
                    .shadow(20.dp, FormaTarjeta, spotColor = EstuColores.Brand900.copy(alpha = 0.25f))
                    .background(Color.White, FormaTarjeta)
                    .border(1.dp, EstuColores.Slate100, FormaTarjeta)
                    .padding(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Row(
                    Modifier.padding(start = 16.dp, end = 8.dp, top = 8.dp, bottom = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Icon(Icons.Outlined.Search, null, tint = EstuColores.Brand500, modifier = Modifier.size(20.dp))
                    BasicTextField(
                        value = estado.texto,
                        onValueChange = onTexto,
                        singleLine = true,
                        textStyle = estilo(14).copy(color = EstuColores.Slate800),
                        cursorBrush = SolidColor(EstuColores.Brand600),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { buscar() }),
                        modifier = Modifier.weight(1f),
                        decorationBox = { campo ->
                            if (estado.texto.isEmpty()) {
                                Text(
                                    "¿Qué tecnicatura, profesorado o instituto buscás?",
                                    style = estilo(14),
                                    color = EstuColores.Slate400,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                )
                            }
                            campo()
                        },
                    )
                }
                BotonPrincipal(texto = "Explorar carreras", onClick = buscar, modifier = Modifier.fillMaxWidth())
            }
            estado.sugerencias?.let { sugerencias ->
                Spacer(Modifier.height(8.dp))
                Sugerencias(
                    sugerencias = sugerencias,
                    onFicha = { id ->
                        foco.clearFocus()
                        onCerrarSugerencias()
                        navegacion.fichaCarrera(id)
                    },
                    onVerTodas = {
                        foco.clearFocus()
                        onCerrarSugerencias()
                        navegacion.buscar()
                    },
                    onVerResultados = {
                        foco.clearFocus()
                        onCerrarSugerencias()
                        navegacion.buscar(texto = estado.consultaSugerida)
                    },
                )
            }

            Spacer(Modifier.height(16.dp))
            Row(
                modifier = Modifier
                    .shadow(1.dp, CircleShape)
                    .background(Color.White.copy(alpha = 0.8f), CircleShape)
                    .border(1.dp, Color.White, CircleShape)
                    .clip(CircleShape)
                    .clickable { navegacion.test() }
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Box(
                    Modifier.size(28.dp).background(EstuColores.Slate900, CircleShape),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Outlined.Explore, null, tint = Color.White, modifier = Modifier.size(14.dp))
                }
                Text(
                    "¿No sabés qué estudiar? Probá el Test Vocacional",
                    style = estilo(14, FontWeight.SemiBold),
                    color = EstuColores.Slate800,
                )
            }

            // Burbujas (celular).
            Spacer(Modifier.height(40.dp))
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(10.dp, Alignment.CenterHorizontally),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                inicio.burbujas.forEach { burbuja ->
                    Text(
                        buildAnnotatedString {
                            withStyle(SpanStyle(color = colorBurbuja(burbuja.tono))) { append("#") }
                            append(burbuja.etiqueta)
                        },
                        style = estilo(12, FontWeight.Bold),
                        color = EstuColores.Slate800,
                        modifier = Modifier
                            .shadow(12.dp, CircleShape, spotColor = EstuColores.Brand600.copy(alpha = 0.3f))
                            .background(Color.White.copy(alpha = 0.94f), CircleShape)
                            .border(1.dp, Color.White.copy(alpha = 0.9f), CircleShape)
                            .clip(CircleShape)
                            .clickable { navegacion.buscar(texto = burbuja.texto) }
                            .padding(horizontal = 16.dp, vertical = 8.dp),
                    )
                }
            }
        }
    }
}

/** Colores de `BURBUJAS` de la web. */
private fun colorBurbuja(tono: String): Color = when (tono) {
    "emerald" -> EstuColores.Emerald600
    "indigo" -> EstuColores.Indigo600
    "amber" -> EstuColores.Amber600
    "rose" -> EstuColores.Rose500
    else -> EstuColores.Brand600
}

/** Desplegable de `inicio.js` (`#home-search-dropdown`). */
@Composable
private fun Sugerencias(
    sugerencias: List<CarreraLista>,
    onFicha: (Int) -> Unit,
    onVerTodas: () -> Unit,
    onVerResultados: () -> Unit,
) {
    Column(
        Modifier
            .fillMaxWidth()
            .shadow(16.dp, FormaCaja)
            .background(Color.White, FormaCaja)
            .border(1.dp, EstuColores.Slate200, FormaCaja)
            .clip(FormaCaja),
    ) {
        if (sugerencias.isEmpty()) {
            Text(
                buildAnnotatedString {
                    append("No encontramos esa carrera. ")
                    withStyle(SpanStyle(color = EstuColores.Brand600, fontWeight = FontWeight.Bold)) {
                        append("Ver todas ➔")
                    }
                },
                style = estilo(12, FontWeight.Medium),
                color = EstuColores.Gray400,
                modifier = Modifier.fillMaxWidth().clickable(onClick = onVerTodas)
                    .padding(horizontal = 16.dp, vertical = 12.dp),
            )
            return@Column
        }
        sugerencias.forEach { carrera ->
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { onFicha(carrera.id) }
                    .padding(horizontal = 16.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Box(
                    Modifier.size(36.dp).background(EstuColores.Brand600, RoundedCornerShape(8.dp)),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        inicialesSugerencia(carrera.instituto.nombre),
                        style = estilo(12, FontWeight.ExtraBold),
                        color = Color.White,
                    )
                }
                Column(Modifier.weight(1f)) {
                    Text(
                        buildAnnotatedString {
                            append(carrera.nombre)
                            withStyle(SpanStyle(fontWeight = FontWeight.Medium, color = EstuColores.Gray500)) {
                                append(" — ${carrera.instituto.nombre}")
                            }
                        },
                        style = estilo(14, FontWeight.Bold),
                        color = EstuColores.Gray800,
                    )
                    Text(
                        (listOf(carrera.area.nombre) + carrera.localidades.take(2)).joinToString(" · "),
                        style = estilo(11),
                        color = EstuColores.Gray400,
                        modifier = Modifier.padding(top = 2.dp),
                    )
                }
                Text("Ver ficha ➔", style = estilo(12, FontWeight.Bold), color = EstuColores.Brand600)
            }
            HorizontalDivider(color = EstuColores.Gray100)
        }
        Text(
            "Ver todos los resultados ➔",
            style = estilo(12, FontWeight.Bold),
            color = EstuColores.Brand600,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().clickable(onClick = onVerResultados).padding(vertical = 8.dp),
        )
    }
}

// ---------------------------------------------------------------------
// Empatía y funcionalidades
// ---------------------------------------------------------------------

@Composable
private fun Empatia(totalPublicadas: Int) {
    Column(
        Modifier.fillMaxWidth().background(Color.White).padding(horizontal = 16.dp, vertical = 56.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp),
    ) {
        Column {
            Text(
                "SABEMOS LO QUE SE SIENTE",
                style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                color = EstuColores.Brand600,
                modifier = Modifier.padding(bottom = 8.dp),
            )
            Text(
                buildAnnotatedString {
                    append("Elegir qué estudiar hoy ")
                    withStyle(SpanStyle(color = EstuColores.Slate400)) { append("no debería ser un laberinto.") }
                },
                style = estiloDisplay(30),
                color = EstuColores.Slate900,
            )
        }
        Text(
            buildAnnotatedString {
                append(
                    "Terminar el secundario o decidir cambiar de rumbo viene cargado de presión. Hoy la " +
                        "información sobre tecnicaturas y profesorados está desparramada en decenas de " +
                        "páginas y redes sociales: cuesta saber los ",
                )
                withStyle(SpanStyle(fontWeight = FontWeight.SemiBold, color = EstuColores.Slate800)) {
                    append("horarios reales, la salida laboral, los requisitos o cuándo cierran las inscripciones")
                }
                append(".")
            },
            style = estilo(16, alto = 1.625f),
            color = EstuColores.Slate600,
        )
        Text(
            buildAnnotatedString {
                append("Creamos ")
                withStyle(SpanStyle(fontWeight = FontWeight.SemiBold, color = EstuColores.Slate800)) {
                    append("EstuGuía")
                }
                append(
                    " para acompañarte sin tecnicismos ni vueltas, con información transparente y " +
                        "orientación real para que decidas con seguridad.",
                )
            },
            style = estilo(14, alto = 1.625f),
            color = EstuColores.Slate500,
        )
        Column(Modifier.padding(top = 8.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Dato(totalPublicadas.toString(), EstuColores.Brand600, "carreras verificadas publicadas en CABA y GBA.")
            Dato(
                "100%",
                EstuColores.Indigo600,
                "gratuito para estudiantes y con fuentes oficiales verificadas.",
            )
            Dato(
                "RIASEC",
                EstuColores.Slate900,
                "test vocacional con puntaje de reglas fijas y aviso de límites.",
            )
        }
    }
    HorizontalDivider(color = EstuColores.Slate100)
}

@Composable
private fun Dato(valor: String, color: Color, texto: String) {
    Column(
        Modifier
            .fillMaxWidth()
            .background(EstuColores.Slate50, FormaCaja)
            .border(1.dp, EstuColores.Slate100, FormaCaja)
            .padding(14.dp),
    ) {
        Text(valor, style = estiloDisplay(24), color = color)
        Text(texto, style = estilo(12, alto = 1.375f), color = EstuColores.Slate600, modifier = Modifier.padding(top = 2.dp))
    }
}

private data class Funcion(
    val icono: ImageVector,
    val titulo: String,
    val texto: String,
    val accion: ((Navegacion) -> Unit)?,
)

private val FUNCIONES = listOf(
    Funcion(
        Icons.Outlined.Tune,
        "Búsqueda con filtros",
        "Filtrá por zona en CABA/GBA, modalidad, turno, duración y gestión estatal o privada.",
    ) { it.buscar() },
    Funcion(
        Icons.Outlined.Verified,
        "Datos verificados",
        "Cada ficha muestra su fuente oficial y la fecha de la última verificación.",
        null,
    ),
    Funcion(
        Icons.Outlined.AutoAwesome,
        "Test vocacional",
        "Puntaje RIASEC con reglas fijas y carreras afines de nuestra base real.",
    ) { it.test() },
    Funcion(
        Icons.Outlined.Handshake,
        "Contacto con institutos",
        "Pedí información solo si vos lo autorizás, con consentimiento expreso.",
        null,
    ),
    Funcion(
        Icons.Outlined.Forum,
        "Comunidad real",
        "Preguntas sobre la cursada y salida laboral respondidas por estudiantes y egresados.",
    ) { it.comunidad() },
    Funcion(
        Icons.Outlined.NotificationsActive,
        "Fechas de inscripción",
        "Guardá tus favoritas y revisá los períodos de inscripción verificados.",
        null,
    ),
)

@Composable
private fun Funcionalidades(navegacion: Navegacion) {
    Column(Modifier.fillMaxWidth().background(Color.White).padding(horizontal = 16.dp, vertical = 64.dp)) {
        Text(
            "Todo lo que necesitás para elegir tu futuro",
            style = estiloDisplay(30).copy(letterSpacing = (-0.5).sp),
            color = EstuColores.Slate900,
        )
        Text(
            "Herramientas claras y confiables diseñadas para acompañarte desde tu primera duda hasta tu inscripción.",
            style = estilo(16),
            color = EstuColores.Slate500,
            modifier = Modifier.padding(top = 12.dp, bottom = 56.dp),
        )
        // Grilla de 2 columnas, como `grid-cols-2` en celular.
        FUNCIONES.chunked(2).forEachIndexed { indice, fila ->
            if (indice > 0) Spacer(Modifier.height(40.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(24.dp)) {
                fila.forEach { funcion ->
                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .then(
                                funcion.accion?.let { accion ->
                                    Modifier.clip(FormaCaja).clickable { accion(navegacion) }
                                } ?: Modifier,
                            ),
                        horizontalAlignment = Alignment.CenterHorizontally,
                    ) {
                        Box(
                            Modifier.size(64.dp).background(EstuColores.Indigo50, CircleShape),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(funcion.icono, null, tint = EstuColores.Indigo600, modifier = Modifier.size(24.dp))
                        }
                        Spacer(Modifier.height(16.dp))
                        Text(
                            funcion.titulo,
                            style = estiloDisplay(14, FontWeight.Bold, 1.375f),
                            color = EstuColores.Slate900,
                            textAlign = TextAlign.Center,
                        )
                        Text(
                            funcion.texto,
                            style = estilo(12, alto = 1.625f),
                            color = EstuColores.Slate500,
                            textAlign = TextAlign.Center,
                            modifier = Modifier.padding(top = 8.dp),
                        )
                    }
                }
            }
        }
    }
}

// ---------------------------------------------------------------------
// Explorador, popularidad y banner
// ---------------------------------------------------------------------

@Composable
private fun Explorador(inicio: Inicio, navegacion: Navegacion) {
    Column(
        Modifier.fillMaxWidth().background(EstuColores.FondoIndigoSuave).padding(horizontal = 16.dp, vertical = 64.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(Icons.Outlined.Layers, null, tint = EstuColores.Indigo600, modifier = Modifier.size(14.dp))
            Text(
                "CATÁLOGO TERCIARIO VERIFICADO",
                style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                color = EstuColores.Indigo600,
            )
        }
        Text(
            "Explorá opciones reales cerca tuyo",
            style = estiloDisplay(30),
            color = EstuColores.Slate900,
            modifier = Modifier.padding(top = 8.dp),
        )
        Text(
            "Buscá sin necesidad de registrarte. Compará duraciones, modalidades y sedes en CABA y GBA " +
                "en menos de 3 pasos.",
            style = estilo(16),
            color = EstuColores.Slate600,
            modifier = Modifier.padding(top = 12.dp),
        )
        Spacer(Modifier.height(32.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(20.dp)) {
            Ventaja(Icons.Outlined.Place, "CABA y GBA", "Sedes por localidad y partido.", Modifier.weight(1f))
            Ventaja(Icons.Outlined.VerifiedUser, "Sin sesgo pago", "El orden depende de tus filtros.", Modifier.weight(1f))
        }
        Spacer(Modifier.height(20.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(20.dp)) {
            Ventaja(
                Icons.Outlined.LocalFireDepartment,
                "Tendencias",
                "Mirá qué carreras interesan más.",
                Modifier.weight(1f),
            )
            Ventaja(Icons.Outlined.Lock, "Tus datos seguros", "Contacto solo si vos autorizás.", Modifier.weight(1f))
        }
        Spacer(Modifier.height(40.dp))
        TarjetaExplorador(inicio, navegacion)

        if (inicio.masGuardadas.isNotEmpty() || inicio.enTendencia.isNotEmpty()) {
            Spacer(Modifier.height(56.dp))
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Icon(Icons.AutoMirrored.Outlined.TrendingUp, null, tint = EstuColores.Indigo600, modifier = Modifier.size(14.dp))
                Text(
                    "LO QUE MÁS INTERESA",
                    style = estilo(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
                    color = EstuColores.Indigo600,
                )
            }
            Text(
                "Qué están mirando otros estudiantes",
                style = estiloDisplay(24),
                color = EstuColores.Slate900,
                modifier = Modifier.padding(top = 8.dp, bottom = 16.dp),
            )
            ListaPopularidad(
                titulo = "Más guardadas esta semana",
                icono = Icons.Outlined.FavoriteBorder,
                rosa = true,
                carreras = inicio.masGuardadas,
                onFicha = navegacion::fichaCarrera,
            )
            Spacer(Modifier.height(16.dp))
            ListaPopularidad(
                titulo = "En tendencia en ${inicio.zonaTendencia.nombre}",
                icono = Icons.Outlined.LocalFireDepartment,
                rosa = false,
                carreras = inicio.enTendencia,
                onFicha = navegacion::fichaCarrera,
            )
        }
        Spacer(Modifier.height(56.dp))
        BannerConversion(navegacion)
    }
}

@Composable
private fun Ventaja(icono: ImageVector, titulo: String, texto: String, modifier: Modifier = Modifier) {
    Row(modifier, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Box(
            Modifier.size(36.dp).shadow(1.dp, FormaBoton).background(Color.White, FormaBoton),
            contentAlignment = Alignment.Center,
        ) {
            Icon(icono, null, tint = EstuColores.Indigo600, modifier = Modifier.size(16.dp))
        }
        Column {
            Text(titulo, style = estiloDisplay(14, FontWeight.Bold), color = EstuColores.Slate900)
            Text(texto, style = estilo(12), color = EstuColores.Slate500, modifier = Modifier.padding(top = 2.dp))
        }
    }
}

@Composable
private fun TarjetaExplorador(inicio: Inicio, navegacion: Navegacion) {
    Column(
        Modifier
            .fillMaxWidth()
            .shadow(20.dp, FormaTarjeta, spotColor = EstuColores.Indigo600.copy(alpha = 0.2f))
            .background(Color.White, FormaTarjeta)
            .border(1.dp, Color.White, FormaTarjeta)
            .padding(16.dp),
    ) {
        // El campo de la web es un formulario que lleva al buscador.
        Row(
            Modifier
                .fillMaxWidth()
                .background(EstuColores.Slate50, FormaBoton)
                .border(1.dp, EstuColores.Slate200.copy(alpha = 0.8f), FormaBoton)
                .clip(FormaBoton)
                .clickable { navegacion.buscar() }
                .padding(horizontal = 14.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Icon(Icons.Outlined.Search, null, tint = EstuColores.Slate400, modifier = Modifier.size(16.dp))
            Text("Filtrar por carrera, instituto o localidad...", style = estilo(14), color = EstuColores.Slate400)
        }
        Row(
            Modifier.padding(top = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            PuntoVerde()
            val total = inicio.totalPublicadas
            Text(
                "$total ${plural(total, "carrera")} ${plural(total, "verificada")}",
                style = estilo(12),
                color = EstuColores.Slate500,
            )
        }
        HorizontalDivider(color = EstuColores.Slate100, modifier = Modifier.padding(top = 16.dp))

        // Áreas (scroll horizontal en celular).
        Row(
            Modifier.fillMaxWidth().padding(top = 16.dp).horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            ChipArea("Todas las áreas", activo = true) { navegacion.buscar() }
            inicio.areas.forEach { area ->
                ChipArea(area.nombre, activo = false) { navegacion.buscar(area = area.id) }
            }
        }

        Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            if (inicio.destacadas.isEmpty()) {
                Column(
                    Modifier
                        .fillMaxWidth()
                        .background(EstuColores.Slate50, FormaCaja)
                        .border(1.dp, EstuColores.Slate100, FormaCaja)
                        .padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text(
                        "Estamos verificando las primeras carreras",
                        style = estilo(14, FontWeight.SemiBold),
                        color = EstuColores.Slate700,
                        textAlign = TextAlign.Center,
                    )
                    Text(
                        "Muy pronto vas a ver acá la oferta publicada por el equipo.",
                        style = estilo(12),
                        color = EstuColores.Slate500,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.padding(top = 4.dp),
                    )
                }
            }
            inicio.destacadas.forEach { carrera -> Destacada(carrera) { navegacion.fichaCarrera(carrera.id) } }
        }
    }
}

@Composable
private fun ChipArea(texto: String, activo: Boolean, onClick: () -> Unit) {
    Text(
        texto,
        style = estilo(12, if (activo) FontWeight.SemiBold else FontWeight.Medium),
        color = if (activo) EstuColores.Indigo600 else EstuColores.Slate600,
        modifier = Modifier
            .clip(FormaBoton)
            .background(if (activo) EstuColores.Indigo50 else Color.Transparent, FormaBoton)
            .clickable(onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 8.dp),
    )
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Destacada(carrera: CarreraBreve, onFicha: () -> Unit) {
    Column(
        Modifier
            .fillMaxWidth()
            .background(EstuColores.Slate50.copy(alpha = 0.6f), FormaCaja)
            .border(1.dp, EstuColores.Slate100, FormaCaja)
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
                itemVerticalAlignment = Alignment.CenterVertically,
            ) {
                EtiquetaGestion(carrera.instituto.gestion, carrera.instituto.gestionNombre, pildora = false)
                EtiquetaChica(
                    "${numeroDecimal(carrera.duracionAnios)} años · ${carrera.area.nombre}",
                    EstuColores.Slate100,
                    EstuColores.Slate600,
                    peso = FontWeight.Medium,
                )
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    Icon(Icons.Outlined.CheckCircle, null, tint = EstuColores.Emerald600, modifier = Modifier.size(12.dp))
                    Text("Verificado", style = estilo(11, FontWeight.Medium), color = EstuColores.Emerald600)
                }
            }
            Text(carrera.nombre, style = estiloDisplay(14, FontWeight.Bold), color = EstuColores.Slate900)
            Text(carrera.instituto.nombre, style = estilo(12), color = EstuColores.Slate500)
        }
        Surface(
            onClick = onFicha,
            shape = FormaBoton,
            color = EstuColores.Indigo600,
            contentColor = Color.White,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text(
                "Ver ficha",
                style = estilo(12, FontWeight.SemiBold),
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
            )
        }
    }
}

/** `parciales/lista_popularidad.html`. */
@Composable
private fun ListaPopularidad(
    titulo: String,
    icono: ImageVector,
    rosa: Boolean,
    carreras: List<CarreraBreve>,
    onFicha: (Int) -> Unit,
) {
    Column(
        Modifier
            .fillMaxWidth()
            .shadow(10.dp, FormaTarjeta, spotColor = EstuColores.Indigo600.copy(alpha = 0.1f))
            .background(Color.White, FormaTarjeta)
            .border(1.dp, Color.White, FormaTarjeta)
            .padding(20.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Box(
                Modifier.size(32.dp).background(if (rosa) EstuColores.Rose50 else EstuColores.Amber50, FormaBoton),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    icono,
                    null,
                    tint = if (rosa) EstuColores.Rose500 else EstuColores.Amber600,
                    modifier = Modifier.size(16.dp),
                )
            }
            Text(titulo, style = estiloDisplay(16, FontWeight.Bold), color = EstuColores.Slate900)
        }
        Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (carreras.isEmpty()) {
                Text(
                    "Todavía no hay suficiente actividad para mostrar este ranking.",
                    style = estilo(12),
                    color = EstuColores.Slate500,
                    modifier = Modifier.fillMaxWidth().background(EstuColores.Slate50, FormaCaja).padding(16.dp),
                )
            }
            carreras.forEachIndexed { indice, carrera ->
                Row(
                    Modifier
                        .fillMaxWidth()
                        .clip(FormaCaja)
                        .background(EstuColores.Slate50.copy(alpha = 0.7f))
                        .border(1.dp, EstuColores.Slate100, FormaCaja)
                        .clickable { onFicha(carrera.id) }
                        .padding(12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Text(
                        "${indice + 1}",
                        style = estiloDisplay(14),
                        color = EstuColores.Slate300,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.width(24.dp),
                    )
                    Column(Modifier.weight(1f)) {
                        Text(
                            carrera.nombre,
                            style = estilo(14, FontWeight.SemiBold),
                            color = EstuColores.Slate900,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                        Text(
                            carrera.instituto.nombre,
                            style = estilo(12),
                            color = EstuColores.Slate500,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    val guardadas = carrera.guardadasSemana
                    if (guardadas != null && guardadas > 0) {
                        Text("$guardadas la guardaron", style = estilo(11, FontWeight.SemiBold), color = EstuColores.Rose600)
                    }
                }
            }
        }
    }
}

@Composable
private fun BannerConversion(navegacion: Navegacion) {
    Column(
        Modifier
            .fillMaxWidth()
            .shadow(12.dp, FormaTarjeta, spotColor = EstuColores.Indigo600.copy(alpha = 0.1f))
            .background(Color.White, FormaTarjeta)
            .border(1.dp, Color.White, FormaTarjeta)
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(24.dp),
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(20.dp)) {
            Box(
                Modifier.size(64.dp).background(EstuColores.Indigo50, FormaCaja),
                contentAlignment = Alignment.Center,
            ) {
                Icon(Icons.Outlined.Explore, null, tint = EstuColores.Indigo600, modifier = Modifier.size(32.dp))
            }
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text(
                    "Empezá hoy a construir tu camino profesional",
                    style = estiloDisplay(24),
                    color = EstuColores.Slate900,
                    textAlign = TextAlign.Center,
                )
                Text(
                    "Descubrí qué áreas van con vos con nuestro cuestionario RIASEC o explorá institutos " +
                        "terciarios cerca de tu zona.",
                    style = estilo(14),
                    color = EstuColores.Slate500,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 6.dp),
                )
            }
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Surface(
                onClick = navegacion::test,
                shape = FormaCaja,
                color = Color.Transparent,
                modifier = Modifier
                    .fillMaxWidth()
                    .shadow(12.dp, FormaCaja, spotColor = EstuColores.Brand600.copy(alpha = 0.6f)),
            ) {
                Row(
                    Modifier.background(DegradePrincipal).padding(horizontal = 28.dp, vertical = 14.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text("Probar test vocacional", style = estilo(14, FontWeight.SemiBold), color = Color.White)
                    Icon(
                        Icons.AutoMirrored.Outlined.ArrowForward,
                        null,
                        tint = Color.White,
                        modifier = Modifier.size(16.dp),
                    )
                }
            }
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Icon(Icons.Outlined.VerifiedUser, null, tint = EstuColores.Emerald600, modifier = Modifier.size(14.dp))
                Text(
                    "100% gratuito para mayores de 18 años",
                    style = estilo(12, FontWeight.Medium),
                    color = EstuColores.Slate500,
                )
            }
        }
    }
}
