package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.VolunteerActivism
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter
import ar.com.estuguia.ui.theme.PlusJakartaSans

/** El logo de WhatsApp del botón (mismo trazado SVG que la web). */
val IconoWhatsapp: ImageVector by lazy {
    ImageVector.Builder("WhatsApp", 24.dp, 24.dp, 24f, 24f).addPath(
        pathData = addPathNodes(
            "M17.47 14.38c-.3-.15-1.75-.86-2.02-.96-.27-.1-.47-.15-.67.15-.2.3-.77.96-.94 1.16-.17.2-.35.22-.64.07" +
                "-.3-.15-1.25-.46-2.38-1.47-.88-.79-1.47-1.76-1.65-2.06-.17-.3-.02-.46.13-.6.13-.13.3-.35.45-.52" +
                ".15-.17.2-.3.3-.5.1-.2.05-.37-.03-.52-.07-.15-.67-1.6-.92-2.2-.24-.58-.49-.5-.67-.5h-.57c-.2 0" +
                "-.52.07-.79.37-.27.3-1.04 1.02-1.04 2.48s1.07 2.88 1.21 3.08c.15.2 2.1 3.2 5.08 4.49.71.31 1.26.49" +
                " 1.69.62.71.23 1.36.2 1.87.12.57-.08 1.75-.72 2-1.41.25-.69.25-1.28.17-1.41-.07-.12-.27-.2-.57-.35z" +
                "M12.04 21.8h-.01a9.8 9.8 0 0 1-5-1.37l-.36-.21-3.72.98 1-3.63-.24-.37a9.82 9.82 0 0 1-1.5-5.24" +
                "c0-5.43 4.42-9.85 9.86-9.85a9.8 9.8 0 0 1 6.97 2.89 9.79 9.79 0 0 1 2.88 6.97c0 5.43-4.42 9.85" +
                "-9.85 9.85zm8.39-18.24A11.78 11.78 0 0 0 12.04 0C5.5 0 .17 5.32.17 11.87c0 2.1.55 4.14 1.6 5.94" +
                "L.07 24l6.33-1.66a11.86 11.86 0 0 0 5.64 1.44h.01c6.54 0 11.87-5.33 11.87-11.88 0-3.17-1.24-6.16" +
                "-3.49-8.4z",
        ),
        fill = SolidColor(Color.White),
    ).build()
}

/**
 * `parciales/orientacion_profesional.html`: acompañamiento con un/a
 * orientador/a vocacional por WhatsApp. [compacta] es la versión de la
 * presentación del test (texto corto).
 */
@Composable
fun TarjetaOrientacion(whatsapp: String, compacta: Boolean = false, modifier: Modifier = Modifier) {
    val uri = LocalUriHandler.current
    Column(
        modifier
            .fillMaxWidth()
            .shadow(12.dp, FormaTarjeta, spotColor = EstuColores.Emerald600.copy(alpha = 0.15f))
            .background(
                Brush.linearGradient(listOf(EstuColores.Emerald50, Color.White, Color.White)),
                FormaTarjeta,
            )
            .border(1.dp, EstuColores.Emerald100, FormaTarjeta)
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp),
    ) {
        Box(
            Modifier
                .size(56.dp)
                .shadow(1.dp, FormaCaja)
                .background(Color.White, FormaCaja)
                .border(1.dp, EstuColores.Emerald100, FormaCaja),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                Icons.Outlined.VolunteerActivism,
                contentDescription = null,
                tint = EstuColores.Emerald600,
                modifier = Modifier.size(28.dp),
            )
        }
        Column {
            Text(
                "ACOMPAÑAMIENTO PROFESIONAL",
                style = TextStyle(
                    fontFamily = Inter,
                    fontWeight = FontWeight.Bold,
                    fontSize = 11.sp,
                    letterSpacing = 0.55.sp,
                ),
                color = EstuColores.Emerald700,
            )
            Text(
                "¿Querés profundizar con un/a orientador/a vocacional?",
                style = TextStyle(
                    fontFamily = PlusJakartaSans,
                    fontWeight = FontWeight.Bold,
                    fontSize = 18.sp,
                    lineHeight = 24.sp,
                ),
                color = EstuColores.Slate900,
                modifier = Modifier.padding(top = 2.dp),
            )
            Text(
                if (compacta) {
                    "Si te quedan dudas, podés consultar y sacar un turno con una persona especializada."
                } else {
                    "El test es un buen punto de partida. Si querés charlar tus dudas, revisar opciones o " +
                        "sacar un turno de orientación vocacional, consultá por WhatsApp."
                },
                style = TextStyle(fontFamily = Inter, fontSize = 14.sp, lineHeight = 21.sp),
                color = EstuColores.Slate600,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
        Surface(
            onClick = { runCatching { uri.openUri(whatsapp) } },
            shape = CircleShape,
            color = EstuColores.Emerald600,
            contentColor = Color.White,
            modifier = Modifier
                .fillMaxWidth()
                .shadow(6.dp, CircleShape, spotColor = EstuColores.Emerald600.copy(alpha = 0.25f)),
        ) {
            Row(
                Modifier.padding(horizontal = 20.dp, vertical = 12.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(IconoWhatsapp, contentDescription = null, modifier = Modifier.size(20.dp))
                Text(
                    "Consultar por WhatsApp",
                    style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.SemiBold, fontSize = 14.sp),
                )
            }
        }
    }
}
