package ar.com.estuguia.ui.navigation

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Dashboard
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.Forum
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import ar.com.estuguia.ui.componentes.PuntoAviso
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter

/**
 * Pestañas de `parciales/menu_movil.html`, en orden. «Admin» la ve solo el
 * equipo ([pestanasVisibles]); el panel del instituto queda en la web.
 */
enum class Pestana(val etiqueta: String, val icono: ImageVector) {
    Inicio("Inicio", Icons.Outlined.Home),
    Buscar("Buscar", Icons.Outlined.Search),
    Test("Test", Icons.Outlined.Explore),
    Comunidad("Comunidad", Icons.Outlined.Forum),
    Admin("Admin", Icons.Outlined.Dashboard),
}

/** Como `{% if es_equipo %}` de la web: sin ser del equipo, no hay Admin. */
fun pestanasVisibles(esEquipo: Boolean): List<Pestana> =
    if (esEquipo) Pestana.entries else Pestana.entries - Pestana.Admin

/**
 * Barra inferior "de vidrio" (`.barra-vidrio`, `.nav-movil`): ícono y
 * texto de 11px; la pestaña activa en blue-600 y el resto slate-500.
 * Con `elegida` nula (perfil, favoritos, consultas) no se marca ninguna.
 * [avisos]: pestañas con algo sin leer y su descripción para TalkBack;
 * llevan el mismo punto rojo que «Mis consultas».
 */
@Composable
fun BarraInferior(
    pestanas: List<Pestana>,
    elegida: Pestana?,
    onElegir: (Pestana) -> Unit,
    avisos: Map<Pestana, String> = emptyMap(),
) {
    Column(Modifier.background(Color.White.copy(alpha = 0.94f))) {
        HorizontalDivider(color = Color.White.copy(alpha = 0.7f))
        HorizontalDivider(color = EstuColores.Slate200.copy(alpha = 0.5f))
        Row(Modifier.fillMaxWidth().navigationBarsPadding()) {
            pestanas.forEach { pestana ->
                val activa = pestana == elegida
                val color = if (activa) EstuColores.Brand600 else EstuColores.Slate500
                val aviso = avisos[pestana]
                Column(
                    modifier = Modifier
                        .weight(1f)
                        .selectable(selected = activa, role = Role.Tab, onClick = { onElegir(pestana) })
                        .then(if (aviso != null) Modifier.semantics { stateDescription = aviso } else Modifier)
                        .padding(top = 9.dp, bottom = 10.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Box {
                        Icon(pestana.icono, contentDescription = null, tint = color, modifier = Modifier.size(20.dp))
                        if (aviso != null) {
                            PuntoAviso(Modifier.align(Alignment.TopEnd).offset(x = 5.dp, y = (-4).dp))
                        }
                    }
                    Text(
                        pestana.etiqueta,
                        style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.SemiBold, fontSize = 11.sp),
                        color = color,
                    )
                }
            }
        }
    }
}
