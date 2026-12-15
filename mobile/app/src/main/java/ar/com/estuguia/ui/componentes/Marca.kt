package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import ar.com.estuguia.R
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.PlusJakartaSans
import kotlin.math.hypot

/** Isotipo de EstuGuía (static/web/img/marca/isotipo.svg). */
@Composable
fun Isotipo(modifier: Modifier = Modifier, tamanio: Dp = 40.dp) {
    Image(
        painter = painterResource(R.drawable.isotipo),
        contentDescription = null,
        modifier = modifier.size(tamanio),
    )
}

/** Logo del encabezado: isotipo + "Estu" (slate-900) "Guía" (brand-600). */
@Composable
fun LogoEstuGuia(
    modifier: Modifier = Modifier,
    tamanioIsotipo: Dp = 36.dp,
    tamanioTexto: TextUnit = 20.sp,
) {
    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Isotipo(tamanio = tamanioIsotipo)
        Text(
            buildAnnotatedString {
                withStyle(SpanStyle(color = EstuColores.Slate900)) { append("Estu") }
                withStyle(SpanStyle(color = EstuColores.Brand600)) { append("Guía") }
            },
            style = TextStyle(
                fontFamily = PlusJakartaSans,
                fontWeight = FontWeight.Bold,
                fontSize = tamanioTexto,
                letterSpacing = (-0.025).em,
            ),
            maxLines = 1,
            softWrap = false,
        )
    }
}

/**
 * Fondo "cielo" de la web (`.hero-sky-bg`): degradé radial azul desde
 * arriba al centro, con dos brillos blancos arriba a los costados.
 */
fun Modifier.fondoCielo(): Modifier = drawBehind {
    val diagonal = hypot(size.width, size.height)
    drawRect(Color.White)
    drawRect(
        Brush.radialGradient(
            0f to EstuColores.Brand400,
            0.32f to EstuColores.Brand300,
            0.68f to EstuColores.Brand100,
            1f to Color.White,
            center = Offset(size.width / 2, 0f),
            radius = diagonal,
        ),
    )
    drawBrillo(Offset(size.width * 0.18f, size.height * 0.15f), diagonal * 0.42f, 0.92f)
    drawBrillo(Offset(size.width * 0.82f, size.height * 0.20f), diagonal * 0.45f, 0.88f)
    // Se funde con el blanco abajo, para que no se note el borde.
    drawRect(
        Brush.verticalGradient(
            0.55f to Color.White.copy(alpha = 0f),
            1f to Color.White,
        ),
    )
}

private fun DrawScope.drawBrillo(centro: Offset, radio: Float, opacidad: Float) {
    drawRect(
        Brush.radialGradient(
            0f to Color.White.copy(alpha = opacidad),
            1f to Color.White.copy(alpha = 0f),
            center = centro,
            radius = radio,
        ),
    )
}
