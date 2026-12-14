package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CloudOff
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material.icons.outlined.LocalFireDepartment
import androidx.compose.material.icons.outlined.SearchOff
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import ar.com.estuguia.ui.formato.inicialesInstituto
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter
import ar.com.estuguia.ui.theme.PlusJakartaSans

/** Forma `rounded-3xl` de las tarjetas de la web. */
val FormaTarjeta = RoundedCornerShape(24.dp)

/** Forma `rounded-2xl`. */
val FormaCaja = RoundedCornerShape(16.dp)

/** Forma `rounded-xl`. */
val FormaBoton = RoundedCornerShape(12.dp)

/** Forma `rounded-md` de las etiquetas chicas. */
val FormaEtiqueta = RoundedCornerShape(6.dp)

/**
 * Logo con las iniciales del instituto (`parciales/iniciales.html`):
 * cuadrado redondeado blue-50 con borde blue-100 y letras blue-600.
 */
@Composable
fun LogoIniciales(nombre: String, modifier: Modifier = Modifier, tamanio: Dp = 64.dp) {
    Box(
        modifier = modifier
            .size(tamanio)
            .background(EstuColores.Brand50, FormaCaja)
            .border(1.dp, EstuColores.Brand100, FormaCaja),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            inicialesInstituto(nombre),
            style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.Black, fontSize = 14.sp),
            color = EstuColores.Brand600,
        )
    }
}

/**
 * Tarjeta blanca de las fichas (`rounded-3xl border-gray-200 shadow-xl`).
 * Con `bordeBlanco` es la de las páginas de catálogo (`border-white`).
 */
@Composable
fun TarjetaFicha(
    modifier: Modifier = Modifier,
    bordeBlanco: Boolean = false,
    relleno: Dp = 24.dp,
    contenido: @Composable ColumnScope.() -> Unit,
) {
    Card(
        shape = FormaTarjeta,
        colors = CardDefaults.cardColors(containerColor = Color.White),
        border = BorderStroke(1.dp, if (bordeBlanco) Color.White else EstuColores.Gray200),
        modifier = modifier.shadow(
            elevation = 10.dp,
            shape = FormaTarjeta,
            ambientColor = EstuColores.Indigo600.copy(alpha = 0.06f),
            spotColor = EstuColores.Indigo600.copy(alpha = 0.06f),
        ),
    ) {
        Column(Modifier.padding(relleno), content = contenido)
    }
}

/** Título de sección de las fichas: 14px, black, mayúsculas, blue-900. */
@Composable
fun TituloSeccionFicha(texto: String, modifier: Modifier = Modifier, color: Color = EstuColores.Brand900) {
    Text(
        texto.uppercase(),
        style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.Black, fontSize = 14.sp, letterSpacing = (-0.2).sp),
        color = color,
        modifier = modifier,
    )
}

/** Subtítulo gris de las cajas laterales: 12px, black, mayúsculas, gray-400. */
@Composable
fun SubtituloFicha(texto: String, modifier: Modifier = Modifier) {
    Text(
        texto.uppercase(),
        style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.Black, fontSize = 12.sp, letterSpacing = 0.6.sp),
        color = EstuColores.Gray400,
        modifier = modifier,
    )
}

/** Etiqueta en píldora (`px-2.5 py-1 rounded-full text-[11px] font-semibold`). */
@Composable
fun Pildora(texto: String, fondo: Color, colorTexto: Color, modifier: Modifier = Modifier) {
    Surface(shape = CircleShape, color = fondo, contentColor = colorTexto, modifier = modifier) {
        Text(
            texto,
            style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.SemiBold, fontSize = 11.sp),
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
        )
    }
}

/** Etiqueta chica redondeada (`px-2 py-0.5 rounded-md text-[11px]`). */
@Composable
fun EtiquetaChica(
    texto: String,
    fondo: Color,
    colorTexto: Color,
    modifier: Modifier = Modifier,
    peso: FontWeight = FontWeight.SemiBold,
    icono: (@Composable () -> Unit)? = null,
) {
    Surface(shape = FormaEtiqueta, color = fondo, contentColor = colorTexto, modifier = modifier) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            icono?.invoke()
            Text(texto, style = TextStyle(fontFamily = Inter, fontWeight = peso, fontSize = 11.sp))
        }
    }
}

/** "Gestión Estatal" (emerald) o "Gestión Privada" (brand), como la web. */
@Composable
fun EtiquetaGestion(gestion: String, nombre: String, pildora: Boolean = true) {
    val (fondo, texto) = if (gestion == "estatal") {
        EstuColores.Emerald50 to EstuColores.Emerald700
    } else {
        EstuColores.Brand50 to EstuColores.Brand700
    }
    if (pildora) {
        Pildora("Gestión $nombre", fondo, texto)
    } else {
        EtiquetaChica("Gestión $nombre", fondo, texto)
    }
}

/**
 * Insignias de popularidad (`parciales/insignias_popularidad.html`):
 * "Más guardada esta semana" (rose) y "En tendencia [en zona]" (amber).
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun InsigniasPopularidad(
    guardada: Boolean,
    tendencia: Boolean,
    modifier: Modifier = Modifier,
    zona: String? = null,
) {
    if (!guardada && !tendencia) return
    FlowRow(
        modifier = modifier,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (guardada) {
            EtiquetaChica(
                "Más guardada esta semana",
                EstuColores.Rose50,
                EstuColores.Rose600,
                icono = { Icon(Icons.Outlined.FavoriteBorder, null, Modifier.size(12.dp)) },
            )
        }
        if (tendencia) {
            EtiquetaChica(
                if (zona != null) "En tendencia en $zona" else "En tendencia",
                EstuColores.Amber50,
                EstuColores.Amber700,
                icono = { Icon(Icons.Outlined.LocalFireDepartment, null, Modifier.size(12.dp)) },
            )
        }
    }
}

/** Punto verde de "N carreras" (`w-2 h-2 rounded-full bg-emerald-500`). */
@Composable
fun PuntoVerde(modifier: Modifier = Modifier) {
    Box(modifier.size(8.dp).background(EstuColores.Emerald500, CircleShape))
}

/**
 * Avatar con iniciales (`parciales/avatar.html`): círculo con el degradé
 * de la marca y anillo blanco.
 */
@Composable
fun AvatarIniciales(
    iniciales: String,
    modifier: Modifier = Modifier,
    tamanio: Dp = 32.dp,
    tamanioTexto: TextUnit = 12.sp,
    anillo: Dp = 2.dp,
) {
    Box(
        modifier = modifier
            .size(tamanio)
            .shadow(1.dp, CircleShape)
            .background(Color.White, CircleShape)
            .padding(anillo)
            .background(DegradePrincipal, CircleShape),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            iniciales.ifBlank { "?" },
            style = TextStyle(fontFamily = PlusJakartaSans, fontWeight = FontWeight.Bold, fontSize = tamanioTexto),
            color = Color.White,
        )
    }
}

/** Título grande de sección (`font-display font-extrabold`). */
@Composable
fun TituloDisplay(texto: String, modifier: Modifier = Modifier, tamanio: TextUnit = 26.sp) {
    Text(
        texto,
        style = MaterialTheme.typography.headlineSmall.copy(fontSize = tamanio, lineHeight = tamanio * 1.2f),
        color = EstuColores.Slate900,
        modifier = modifier,
    )
}

/** Ruedita centrada mientras llega la primera respuesta. */
@Composable
fun CargandoPantalla(modifier: Modifier = Modifier) {
    Box(modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        CircularProgressIndicator(color = EstuColores.Brand600, modifier = Modifier.size(32.dp))
    }
}

/**
 * Error de red al abrir una pantalla. En la web la página directamente
 * no carga; en la app se ofrece reintentar.
 */
@Composable
fun ErrorCarga(onReintentar: () -> Unit, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier.fillMaxSize().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Icon(Icons.Outlined.CloudOff, null, tint = EstuColores.Slate400, modifier = Modifier.size(40.dp))
        Text(
            "No pudimos conectarnos con EstuGuía",
            style = MaterialTheme.typography.titleLarge,
            color = EstuColores.Slate900,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 16.dp),
        )
        Text(
            "Revisá tu conexión a internet e intentá de nuevo.",
            style = MaterialTheme.typography.bodyMedium,
            color = EstuColores.Slate500,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 6.dp, bottom = 20.dp),
        )
        BotonPrincipal(texto = "Reintentar", onClick = onReintentar, icono = null)
    }
}

/** Página no encontrada (404): la carrera o el instituto no está publicado. */
@Composable
fun NoEncontrada(texto: String, onVolver: () -> Unit, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier.fillMaxSize().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Icon(Icons.Outlined.SearchOff, null, tint = EstuColores.Slate400, modifier = Modifier.size(40.dp))
        Text(
            texto,
            style = MaterialTheme.typography.titleLarge,
            color = EstuColores.Slate900,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 16.dp, bottom = 20.dp),
        )
        BotonPrincipal(texto = "Buscar carreras", onClick = onVolver)
    }
}
