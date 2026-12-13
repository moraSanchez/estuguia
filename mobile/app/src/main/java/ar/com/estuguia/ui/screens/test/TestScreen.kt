package ar.com.estuguia.ui.screens.test

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Psychology
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview
import ar.com.estuguia.ui.componentes.InvitacionCuenta
import ar.com.estuguia.ui.componentes.PantallaPestana
import ar.com.estuguia.ui.componentes.SeccionEnPreparacion
import ar.com.estuguia.ui.theme.EstuGuiaTheme

/**
 * Pestaña del test vocacional. Por ahora (Bloque 2) solo invita a crear
 * la cuenta; el test completo contra la API llega en un bloque siguiente.
 */
@Composable
fun TestScreen(
    invitada: Boolean,
    onIniciarSesion: () -> Unit,
    onCrearCuenta: () -> Unit,
) {
    PantallaPestana {
        if (invitada) {
            InvitacionCuenta(
                icono = Icons.Outlined.Psychology,
                titulo = "Descubrí qué carrera va con vos",
                texto = "Creá tu cuenta o iniciá sesión para hacer el test vocacional " +
                    "y guardar tu resultado.",
                onIniciarSesion = onIniciarSesion,
                onCrearCuenta = onCrearCuenta,
            )
        } else {
            SeccionEnPreparacion(
                icono = Icons.Outlined.Psychology,
                titulo = "Test vocacional",
                texto = "Estamos preparando el test vocacional para la app.",
            )
        }
    }
}

@Preview(showBackground = true, heightDp = 600)
@Composable
private fun TestInvitadaPreview() {
    EstuGuiaTheme { TestScreen(invitada = true, onIniciarSesion = {}, onCrearCuenta = {}) }
}
