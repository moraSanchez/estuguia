package ar.com.estuguia.ui.screens.admin

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.componentes.ChipFiltro
import ar.com.estuguia.ui.componentes.DegradePrincipal
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.theme.EstuColores

// Piezas que comparten las secciones del panel.

/** Los botones del panel (`parciales/boton_moderar.html` y la tabla de `panel.html`). */
@Composable
internal fun BotonPanel(
    texto: String,
    variante: VarianteAccion,
    onClick: () -> Unit,
    icono: ImageVector? = null,
    habilitado: Boolean = true,
    enviando: Boolean = false,
) {
    val fondo: Brush
    val borde: Color
    val color: Color
    when (variante) {
        VarianteAccion.Ok -> {
            fondo = DegradePrincipal
            borde = Color.Transparent
            color = Color.White
        }
        VarianteAccion.Neutro -> {
            fondo = SolidColor(Color.White)
            borde = EstuColores.Slate200
            color = EstuColores.Slate600
        }
        VarianteAccion.Aviso -> {
            fondo = SolidColor(EstuColores.Amber50)
            borde = EstuColores.Amber200
            color = EstuColores.Amber700
        }
        VarianteAccion.Peligro -> {
            fondo = SolidColor(EstuColores.Rose50)
            borde = EstuColores.Rose200
            color = EstuColores.Rose700
        }
    }
    Row(
        Modifier
            .alpha(if (habilitado || enviando) 1f else 0.5f)
            .clip(CircleShape)
            .background(fondo, CircleShape)
            .border(1.dp, borde, CircleShape)
            .clickable(enabled = habilitado, role = Role.Button, onClick = onClick)
            .heightIn(min = 44.dp)
            .padding(horizontal = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (enviando) {
            CircularProgressIndicator(Modifier.size(16.dp), color = color, strokeWidth = 2.dp)
        } else if (icono != null) {
            Icon(icono, contentDescription = null, tint = color, modifier = Modifier.size(16.dp))
        }
        Text(texto, style = estilo(13, FontWeight.SemiBold), color = color)
    }
}

@Composable
internal fun Paginacion(pagina: Int, paginas: Int, onIr: (Int) -> Unit) {
    Row(
        Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (pagina > 1) ChipFiltro("← Anterior", activo = false, onClick = { onIr(pagina - 1) })
        Text("Página $pagina de $paginas", style = estilo(12), color = EstuColores.Slate500)
        if (pagina < paginas) ChipFiltro("Siguiente →", activo = false, onClick = { onIr(pagina + 1) })
    }
}

@Composable
internal fun TextoVacio(texto: String) {
    Text(
        texto,
        style = estilo(14),
        color = EstuColores.Slate500,
        textAlign = TextAlign.Center,
        modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp),
    )
}

/** El punto verde con los borradores listos; nada si no hay. */
@Composable
internal fun ListasParaPublicar(cantidad: Int) {
    val texto = textoListasParaPublicar(cantidad) ?: return
    Row(
        Modifier.padding(top = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Box(Modifier.size(8.dp).background(EstuColores.Emerald500, CircleShape))
        Text(texto, style = estilo(13, FontWeight.Medium), color = EstuColores.Slate600)
    }
}
