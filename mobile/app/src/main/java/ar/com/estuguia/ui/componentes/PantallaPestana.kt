package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstuColores

/**
 * Pantalla simple con scroll sobre el fondo de la web. Las barras superior
 * e inferior las pone el `Scaffold` principal.
 */
@Composable
fun PantallaPestana(contenido: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxSize().background(EstuColores.FondoBuscar)) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            content = contenido,
        )
    }
}

/** Ícono redondo con fondo de marca, para encabezar tarjetas. */
@Composable
fun IconoRedondo(icono: ImageVector, modifier: Modifier = Modifier) {
    Box(
        modifier = modifier.size(56.dp).background(EstuColores.Brand50, CircleShape),
        contentAlignment = Alignment.Center,
    ) {
        Icon(icono, contentDescription = null, tint = EstuColores.Brand600, modifier = Modifier.size(28.dp))
    }
}
