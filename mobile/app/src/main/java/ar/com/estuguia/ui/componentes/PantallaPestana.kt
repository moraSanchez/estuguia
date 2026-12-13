package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstuColores

/** Barra superior blanca con el logo, como `parciales/nav.html`. */
@Composable
fun BarraSuperior(acciones: @Composable RowScope.() -> Unit = {}) {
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
                Row(verticalAlignment = Alignment.CenterVertically, content = acciones)
            }
            HorizontalDivider(color = EstuColores.Slate200.copy(alpha = 0.7f))
        }
    }
}

/**
 * Pantalla de una pestaña de la barra inferior: barra superior y contenido
 * con scroll sobre el fondo de la web. El margen inferior de la barra de
 * navegación lo aplica el `Scaffold` principal.
 */
@Composable
fun PantallaPestana(contenido: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxSize().background(EstuColores.FondoBuscar)) {
        BarraSuperior()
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

/**
 * Tarjeta para quien explora sin cuenta: explica qué gana registrándose y
 * ofrece iniciar sesión o crear la cuenta.
 */
@Composable
fun InvitacionCuenta(
    icono: ImageVector,
    titulo: String,
    texto: String,
    onIniciarSesion: () -> Unit,
    onCrearCuenta: () -> Unit,
    modifier: Modifier = Modifier,
) {
    TarjetaCentrada(icono, titulo, texto, modifier) {
        Spacer(Modifier.height(20.dp))
        BotonPrincipal(texto = "Crear cuenta", onClick = onCrearCuenta, modifier = Modifier.fillMaxWidth())
        Spacer(Modifier.height(10.dp))
        BotonSecundario(texto = "Iniciar sesión", onClick = onIniciarSesion, modifier = Modifier.fillMaxWidth())
    }
}

/** Tarjeta temporal para una sección que todavía no está en la app. */
@Composable
fun SeccionEnPreparacion(
    icono: ImageVector,
    titulo: String,
    texto: String,
    modifier: Modifier = Modifier,
) {
    TarjetaCentrada(icono, titulo, texto, modifier)
}

@Composable
private fun TarjetaCentrada(
    icono: ImageVector,
    titulo: String,
    texto: String,
    modifier: Modifier = Modifier,
    extra: @Composable ColumnScope.() -> Unit = {},
) {
    TarjetaEstuGuia(grande = true, modifier = modifier.widthIn(max = 448.dp).fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            IconoRedondo(icono)
            Spacer(Modifier.height(16.dp))
            Text(
                titulo,
                style = MaterialTheme.typography.titleLarge,
                color = EstuColores.Slate900,
                textAlign = TextAlign.Center,
            )
            Spacer(Modifier.height(8.dp))
            Text(
                texto,
                style = MaterialTheme.typography.bodyMedium,
                color = EstuColores.Slate600,
                textAlign = TextAlign.Center,
            )
            extra()
        }
    }
}
