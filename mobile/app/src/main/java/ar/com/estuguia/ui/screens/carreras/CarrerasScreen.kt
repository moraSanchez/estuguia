package ar.com.estuguia.ui.screens.carreras

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Layers
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.data.model.AreaEstudio
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.InstitutoResumen
import ar.com.estuguia.ui.componentes.BotonPrincipal
import ar.com.estuguia.ui.componentes.BotonSecundario
import ar.com.estuguia.ui.componentes.CajaAviso
import ar.com.estuguia.ui.componentes.Etiqueta
import ar.com.estuguia.ui.componentes.LogoEstuGuia
import ar.com.estuguia.ui.componentes.TarjetaEstuGuia
import ar.com.estuguia.ui.componentes.Tono
import ar.com.estuguia.ui.componentes.fondoCielo
import ar.com.estuguia.ui.theme.EstiloEtiquetaChica
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.EstuGuiaTheme

@Composable
fun CarrerasScreen(viewModel: CarrerasViewModel = viewModel(factory = CarrerasViewModel.Factory)) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    CarrerasContenido(
        estado = estado,
        onConsulta = viewModel::cambiarConsulta,
        onReintentar = viewModel::reintentar,
        onCargarMas = viewModel::cargarMas,
        onCerrarSesion = viewModel::cerrarSesion,
    )
}

/** Pantalla "Buscar carreras" con el estilo de `web/buscar.html`. */
@Composable
private fun CarrerasContenido(
    estado: CarrerasUiState,
    onConsulta: (String) -> Unit,
    onReintentar: () -> Unit,
    onCargarMas: () -> Unit,
    onCerrarSesion: () -> Unit,
) {
    val lista = rememberLazyListState()
    val cercaDelFinal by remember {
        derivedStateOf {
            val ultimo = lista.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
            ultimo >= lista.layoutInfo.totalItemsCount - 4
        }
    }
    // Se reevalúa al llegar cada página, por si la lista sigue siendo corta.
    LaunchedEffect(cercaDelFinal, estado.carreras.size) {
        if (cercaDelFinal) onCargarMas()
    }

    Scaffold(
        topBar = { BarraSuperior(onCerrarSesion) },
        containerColor = EstuColores.FondoBuscar,
    ) { padding ->
        LazyColumn(
            state = lista,
            contentPadding = PaddingValues(bottom = 32.dp),
            modifier = Modifier.fillMaxSize().padding(padding),
        ) {
            item(key = "encabezado") { Encabezado(estado.consulta, onConsulta) }

            when {
                estado.cargando && estado.carreras.isEmpty() -> item(key = "cargando") {
                    Box(Modifier.fillMaxWidth().padding(48.dp), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(color = EstuColores.Brand600)
                    }
                }
                estado.error != null -> item(key = "error") {
                    Column(
                        Modifier.fillMaxWidth().padding(16.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                    ) {
                        CajaAviso(
                            estado.error,
                            tono = Tono.Error,
                            icono = Icons.Outlined.ErrorOutline,
                            modifier = Modifier.fillMaxWidth(),
                        )
                        Spacer(Modifier.height(12.dp))
                        BotonSecundario("Reintentar", onClick = onReintentar)
                    }
                }
                estado.carreras.isEmpty() -> item(key = "vacio") { SinResultados(estado.consulta) }
                else -> {
                    item(key = "total") {
                        Text(
                            if (estado.total == 1) "1 carrera encontrada"
                            else "${estado.total} carreras encontradas",
                            style = MaterialTheme.typography.labelMedium,
                            color = EstuColores.Slate500,
                            modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 20.dp, bottom = 12.dp),
                        )
                    }
                    items(estado.carreras, key = { it.id }) { carrera ->
                        TarjetaCarrera(
                            carrera,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp),
                        )
                    }
                    if (estado.cargandoMas) {
                        item(key = "cargando-mas") {
                            Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                                CircularProgressIndicator(color = EstuColores.Brand600)
                            }
                        }
                    }
                    estado.errorMas?.let { error ->
                        item(key = "error-mas") {
                            Column(
                                Modifier.fillMaxWidth().padding(16.dp),
                                horizontalAlignment = Alignment.CenterHorizontally,
                            ) {
                                Text(error, color = EstuColores.Rose600, textAlign = TextAlign.Center)
                                TextButton(onClick = onCargarMas) { Text("Reintentar") }
                            }
                        }
                    }
                }
            }
        }
    }
}

/** Barra superior blanca con el logo, como `parciales/nav.html`. */
@Composable
private fun BarraSuperior(onCerrarSesion: () -> Unit) {
    Surface(color = Color.White.copy(alpha = 0.92f)) {
        Column {
            Row(
                modifier = Modifier
                    .statusBarsPadding()
                    .fillMaxWidth()
                    .height(64.dp)
                    .padding(horizontal = 16.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                LogoEstuGuia()
                TextButton(onClick = onCerrarSesion) {
                    Text("Salir", style = MaterialTheme.typography.labelLarge, color = EstuColores.Slate600)
                }
            }
            HorizontalDivider(color = EstuColores.Slate200.copy(alpha = 0.7f))
        }
    }
}

/** Encabezado con fondo "cielo", título y buscador en píldora. */
@Composable
private fun Encabezado(consulta: String, onConsulta: (String) -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .fondoCielo()
            .padding(horizontal = 16.dp, vertical = 36.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Icon(
                Icons.Outlined.Layers,
                contentDescription = null,
                tint = EstuColores.Indigo600,
                modifier = Modifier.size(14.dp),
            )
            Text(
                "CATÁLOGO TERCIARIO VERIFICADO · CABA Y GBA",
                style = EstiloEtiquetaChica,
                color = EstuColores.Indigo600,
            )
        }
        Spacer(Modifier.height(8.dp))
        Text(
            "Buscá tu carrera terciaria",
            style = MaterialTheme.typography.displaySmall,
            color = EstuColores.Slate900,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(8.dp))
        Text(
            "Tecnicaturas superiores y profesorados con fuente oficial y fecha de verificación.",
            style = MaterialTheme.typography.bodyMedium,
            color = EstuColores.Slate600,
            textAlign = TextAlign.Center,
            modifier = Modifier.widthIn(max = 480.dp),
        )
        Spacer(Modifier.height(24.dp))
        Buscador(consulta, onConsulta)
    }
}

/** Buscador en píldora blanca con lupa y botón "Buscar" con degradé. */
@Composable
private fun Buscador(consulta: String, onConsulta: (String) -> Unit) {
    val foco = LocalFocusManager.current
    Row(
        modifier = Modifier
            .widthIn(max = 640.dp)
            .fillMaxWidth()
            .shadow(16.dp, CircleShape, ambientColor = EstuColores.Brand900, spotColor = EstuColores.Brand900.copy(alpha = 0.25f))
            .background(Color.White, CircleShape)
            .padding(start = 16.dp, end = 6.dp, top = 6.dp, bottom = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(
            Icons.Outlined.Search,
            contentDescription = null,
            tint = EstuColores.Brand500,
            modifier = Modifier.size(20.dp),
        )
        Spacer(Modifier.size(10.dp))
        BasicTextField(
            value = consulta,
            onValueChange = onConsulta,
            singleLine = true,
            textStyle = MaterialTheme.typography.bodyMedium.copy(color = EstuColores.Slate800),
            cursorBrush = SolidColor(EstuColores.Brand600),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { foco.clearFocus() }),
            modifier = Modifier.weight(1f),
            decorationBox = { campo ->
                Box(contentAlignment = Alignment.CenterStart) {
                    if (consulta.isEmpty()) {
                        Text(
                            "Carrera, instituto o localidad",
                            style = MaterialTheme.typography.bodyMedium,
                            color = EstuColores.Slate400,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    campo()
                }
            },
        )
        if (consulta.isNotEmpty()) {
            IconButton(onClick = { onConsulta("") }, modifier = Modifier.size(36.dp)) {
                Icon(
                    Icons.Outlined.Close,
                    contentDescription = "Borrar búsqueda",
                    tint = EstuColores.Slate400,
                    modifier = Modifier.size(18.dp),
                )
            }
        }
        // La búsqueda es automática al escribir; el botón cierra el teclado.
        BotonPrincipal(
            texto = "Buscar",
            onClick = { foco.clearFocus() },
            icono = null,
            modifier = Modifier.height(40.dp),
        )
    }
}

@Composable
private fun SinResultados(consulta: String) {
    Column(
        Modifier.fillMaxWidth().padding(horizontal = 32.dp, vertical = 48.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Icon(
            Icons.Outlined.Search,
            contentDescription = null,
            tint = EstuColores.Slate300,
            modifier = Modifier.size(40.dp),
        )
        Spacer(Modifier.height(12.dp))
        Text(
            if (consulta.isBlank()) "Todavía no hay carreras publicadas."
            else "No encontramos carreras para «${consulta.trim()}».",
            style = MaterialTheme.typography.titleSmall,
            color = EstuColores.Slate700,
            textAlign = TextAlign.Center,
        )
        if (consulta.isNotBlank()) {
            Spacer(Modifier.height(4.dp))
            Text(
                "Probá con otra palabra o revisá cómo está escrita.",
                style = MaterialTheme.typography.bodySmall,
                color = EstuColores.Slate500,
                textAlign = TextAlign.Center,
            )
        }
    }
}

/** Tarjeta de carrera, igual a `parciales/tarjeta_carrera.html`. */
@Composable
private fun TarjetaCarrera(carrera: CarreraLista, modifier: Modifier = Modifier) {
    TarjetaEstuGuia(modifier = modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top,
            ) {
                Etiqueta(carrera.instituto.gestionNombre, tono = Tono.Marca)
                Spacer(Modifier.size(8.dp))
                Text(
                    carrera.area.nombre.uppercase(),
                    style = EstiloEtiquetaChica.copy(fontWeight = FontWeight.Bold),
                    color = EstuColores.Slate500,
                    textAlign = TextAlign.End,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f, fill = false),
                )
            }
            Spacer(Modifier.height(8.dp))
            Text(carrera.nombre, style = MaterialTheme.typography.titleMedium, color = EstuColores.Slate900)
            Spacer(Modifier.height(4.dp))
            Text(
                carrera.instituto.nombre,
                style = MaterialTheme.typography.bodySmall.copy(fontWeight = FontWeight.SemiBold),
                color = EstuColores.Slate500,
            )
            Spacer(Modifier.height(6.dp))
            Text(
                "Ubicación: ${textoUbicacion(carrera.localidades)}",
                style = MaterialTheme.typography.bodySmall,
                color = EstuColores.Slate400,
            )
            Text(
                "Modalidad: ${textoModalidad(carrera.modalidades)} (${formatearDuracion(carrera.duracionAnios)})",
                style = MaterialTheme.typography.bodySmall,
                color = EstuColores.Slate400,
            )
            if (carrera.pendienteDeActualizacion) {
                Spacer(Modifier.height(12.dp))
                HorizontalDivider(color = EstuColores.Slate100)
                Spacer(Modifier.height(10.dp))
                Text(
                    "⏳ Pendiente de actualización",
                    style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.SemiBold),
                    color = EstuColores.Amber700,
                )
            }
        }
    }
}

/** `"2.5"` → `"2,5 años"`, `"3.0"` → `"3 años"`, `"1"` → `"1 año"`. */
internal fun formatearDuracion(decimal: String): String {
    val valor = decimal.toBigDecimalOrNull()?.stripTrailingZeros()?.toPlainString()
        ?: return decimal
    val unidad = if (valor == "1") "año" else "años"
    return "${valor.replace('.', ',')} $unidad"
}

internal fun nombreModalidad(valor: String): String = when (valor) {
    "presencial" -> "Presencial"
    "semipresencial" -> "Semipresencial"
    "a_distancia" -> "A distancia"
    else -> valor
}

/** Como la web: localidades separadas por " · " o "A confirmar". */
internal fun textoUbicacion(localidades: List<String>): String =
    localidades.joinToString(" · ").ifEmpty { "A confirmar" }

/** Como la web: modalidades separadas por coma o "A confirmar". */
internal fun textoModalidad(modalidades: List<String>): String =
    modalidades.joinToString(", ") { nombreModalidad(it) }.ifEmpty { "A confirmar" }

@Preview(showBackground = true, heightDp = 900)
@Composable
private fun CarrerasPreview() {
    val ejemplo = CarreraLista(
        id = 1,
        nombre = "Analista de Sistemas",
        titulo = "Analista de Sistemas de Computación",
        duracionAnios = "3.0",
        area = AreaEstudio(1, "Informática", "IC"),
        instituto = InstitutoResumen(1, "Escuela Da Vinci", "privada", "Privada"),
        modalidades = listOf("presencial", "a_distancia"),
        localidades = listOf("Balvanera"),
        pendienteDeActualizacion = true,
    )
    EstuGuiaTheme {
        CarrerasContenido(
            estado = CarrerasUiState(
                carreras = listOf(ejemplo, ejemplo.copy(id = 2, pendienteDeActualizacion = false)),
                total = 2,
                cargando = false,
                nombreUsuario = "Ana",
            ),
            onConsulta = {},
            onReintentar = {},
            onCargarMas = {},
            onCerrarSesion = {},
        )
    }
}
