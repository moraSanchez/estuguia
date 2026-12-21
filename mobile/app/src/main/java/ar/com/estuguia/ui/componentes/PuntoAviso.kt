package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstuColores

/**
 * Punto rojo de «sin leer» (`bg-rose-500 ring-2 ring-white` de la web):
 * el de «Mis consultas», «Comunidad» y su campana. Solo el punto: la
 * cantidad va en la descripción del botón para TalkBack.
 */
@Composable
fun PuntoAviso(modifier: Modifier = Modifier) {
    Box(
        modifier
            .size(12.dp)
            .background(Color.White, CircleShape)
            .padding(2.dp)
            .background(EstuColores.Rose500, CircleShape),
    )
}

/** «1 respuesta sin leer», «3 respuestas sin leer». */
fun textoSinLeer(cantidad: Int): String =
    if (cantidad == 1) "1 respuesta sin leer" else "$cantidad respuestas sin leer"
