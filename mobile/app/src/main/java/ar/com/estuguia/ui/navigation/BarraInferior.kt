package ar.com.estuguia.ui.navigation

import androidx.compose.foundation.layout.Column
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Psychology
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material.icons.outlined.Psychology
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstuColores

/** Pestañas de la barra inferior, en orden. */
enum class Pestana(
    val ruta: Any,
    val etiqueta: String,
    val icono: ImageVector,
    val iconoElegido: ImageVector,
) {
    Buscar(RutaBuscar, "Buscar", Icons.Outlined.Search, Icons.Filled.Search),
    Test(RutaTest, "Test", Icons.Outlined.Psychology, Icons.Filled.Psychology),
    Favoritos(RutaFavoritos, "Favoritos", Icons.Outlined.FavoriteBorder, Icons.Filled.Favorite),
    Perfil(RutaPerfil, "Perfil", Icons.Outlined.Person, Icons.Filled.Person),
}

/** Barra inferior blanca con borde superior suave y la pestaña en azul marca. */
@Composable
fun BarraInferior(elegida: Pestana, onElegir: (Pestana) -> Unit) {
    Column {
        HorizontalDivider(color = EstuColores.Slate200.copy(alpha = 0.7f))
        NavigationBar(containerColor = Color.White, tonalElevation = 0.dp) {
            Pestana.entries.forEach { pestana ->
                val esElegida = pestana == elegida
                NavigationBarItem(
                    selected = esElegida,
                    onClick = { if (!esElegida) onElegir(pestana) },
                    icon = {
                        Icon(
                            if (esElegida) pestana.iconoElegido else pestana.icono,
                            contentDescription = null,
                        )
                    },
                    label = { Text(pestana.etiqueta, style = MaterialTheme.typography.labelMedium) },
                    colors = NavigationBarItemDefaults.colors(
                        selectedIconColor = EstuColores.Brand600,
                        selectedTextColor = EstuColores.Brand600,
                        indicatorColor = EstuColores.Brand50,
                        unselectedIconColor = EstuColores.Slate500,
                        unselectedTextColor = EstuColores.Slate500,
                    ),
                )
            }
        }
    }
}
