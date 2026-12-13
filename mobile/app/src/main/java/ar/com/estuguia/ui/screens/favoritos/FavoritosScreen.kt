package ar.com.estuguia.ui.screens.favoritos

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview
import ar.com.estuguia.ui.componentes.InvitacionCuenta
import ar.com.estuguia.ui.componentes.PantallaPestana
import ar.com.estuguia.ui.componentes.SeccionEnPreparacion
import ar.com.estuguia.ui.theme.EstuGuiaTheme

/**
 * Pestaña de favoritos. Por ahora (Bloque 2) solo invita a crear la
 * cuenta; la lista contra la API llega en un bloque siguiente.
 */
@Composable
fun FavoritosScreen(
    invitada: Boolean,
    onIniciarSesion: () -> Unit,
    onCrearCuenta: () -> Unit,
) {
    PantallaPestana {
        if (invitada) {
            InvitacionCuenta(
                icono = Icons.Outlined.FavoriteBorder,
                titulo = "Guardá tus carreras favoritas",
                texto = "Iniciá sesión para guardar carreras y volver a encontrarlas rápido.",
                onIniciarSesion = onIniciarSesion,
                onCrearCuenta = onCrearCuenta,
            )
        } else {
            SeccionEnPreparacion(
                icono = Icons.Outlined.FavoriteBorder,
                titulo = "Tus favoritos",
                texto = "Estamos preparando tus favoritos para la app.",
            )
        }
    }
}

@Preview(showBackground = true, heightDp = 600)
@Composable
private fun FavoritosInvitadaPreview() {
    EstuGuiaTheme { FavoritosScreen(invitada = true, onIniciarSesion = {}, onCrearCuenta = {}) }
}
