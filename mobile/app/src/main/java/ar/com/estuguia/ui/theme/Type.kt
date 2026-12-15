package ar.com.estuguia.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import ar.com.estuguia.R

/** Fuente variable con una instancia por peso (API 26+). */
private fun variable(recurso: Int, vararg pesos: Int) = FontFamily(
    pesos.map { peso ->
        Font(
            resId = recurso,
            weight = FontWeight(peso),
            variationSettings = FontVariation.Settings(FontVariation.weight(peso)),
        )
    },
)

/** Texto de la web: Inter. */
val Inter = variable(R.font.inter, 400, 500, 600, 700, 800)

/** Títulos de la web (`font-display`): Plus Jakarta Sans. */
val PlusJakartaSans = variable(R.font.plus_jakarta_sans, 600, 700, 800)

// `tracking-tight` de Tailwind
private val Ajustado = (-0.025).em

val EstuTipografia = Typography(
    displaySmall = TextStyle(
        fontFamily = PlusJakartaSans, fontWeight = FontWeight.ExtraBold,
        fontSize = 30.sp, lineHeight = 36.sp, letterSpacing = Ajustado,
    ),
    headlineMedium = TextStyle(
        fontFamily = PlusJakartaSans, fontWeight = FontWeight.ExtraBold,
        fontSize = 26.sp, lineHeight = 32.sp, letterSpacing = Ajustado,
    ),
    headlineSmall = TextStyle(
        fontFamily = PlusJakartaSans, fontWeight = FontWeight.ExtraBold,
        fontSize = 24.sp, lineHeight = 30.sp, letterSpacing = Ajustado,
    ),
    titleLarge = TextStyle(
        fontFamily = PlusJakartaSans, fontWeight = FontWeight.Bold,
        fontSize = 20.sp, lineHeight = 26.sp, letterSpacing = Ajustado,
    ),
    titleMedium = TextStyle(
        fontFamily = Inter, fontWeight = FontWeight.Bold,
        fontSize = 16.sp, lineHeight = 22.sp, letterSpacing = Ajustado,
    ),
    titleSmall = TextStyle(
        fontFamily = Inter, fontWeight = FontWeight.SemiBold,
        fontSize = 14.sp, lineHeight = 20.sp,
    ),
    bodyLarge = TextStyle(
        fontFamily = Inter, fontWeight = FontWeight.Normal,
        fontSize = 16.sp, lineHeight = 24.sp,
    ),
    bodyMedium = TextStyle(
        fontFamily = Inter, fontWeight = FontWeight.Normal,
        fontSize = 14.sp, lineHeight = 20.sp,
    ),
    bodySmall = TextStyle(
        fontFamily = Inter, fontWeight = FontWeight.Medium,
        fontSize = 12.sp, lineHeight = 16.sp,
    ),
    labelLarge = TextStyle(
        fontFamily = Inter, fontWeight = FontWeight.SemiBold,
        fontSize = 14.sp, lineHeight = 20.sp,
    ),
    labelMedium = TextStyle(
        fontFamily = Inter, fontWeight = FontWeight.SemiBold,
        fontSize = 12.sp, lineHeight = 16.sp,
    ),
    labelSmall = TextStyle(
        fontFamily = Inter, fontWeight = FontWeight.Bold,
        fontSize = 11.sp, lineHeight = 14.sp,
    ),
)

/** Etiqueta de campo de la web: 11px, negrita, mayúsculas, espaciada. */
val EstiloEtiquetaCampo = TextStyle(
    fontFamily = Inter, fontWeight = FontWeight.Bold,
    fontSize = 11.sp, lineHeight = 14.sp, letterSpacing = 0.05.em,
)

/** Etiquetas chicas de las tarjetas: 10px, extrabold, mayúsculas. */
val EstiloEtiquetaChica = TextStyle(
    fontFamily = Inter, fontWeight = FontWeight.ExtraBold,
    fontSize = 10.sp, lineHeight = 14.sp, letterSpacing = 0.05.em,
)
