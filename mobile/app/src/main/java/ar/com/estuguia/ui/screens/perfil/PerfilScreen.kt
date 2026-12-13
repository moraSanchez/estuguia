package ar.com.estuguia.ui.screens.perfil

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.outlined.AccountCircle
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ar.com.estuguia.ui.componentes.BotonSecundario
import ar.com.estuguia.ui.componentes.DegradePrincipal
import ar.com.estuguia.ui.componentes.InvitacionCuenta
import ar.com.estuguia.ui.componentes.PantallaPestana
import ar.com.estuguia.ui.componentes.TarjetaEstuGuia
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.EstuGuiaTheme

@Composable
fun PerfilScreen(
    onIniciarSesion: () -> Unit,
    onCrearCuenta: () -> Unit,
    viewModel: PerfilViewModel = viewModel(factory = PerfilViewModel.Factory),
) {
    val estado by viewModel.estado.collectAsStateWithLifecycle()
    PerfilContenido(
        estado = estado,
        onIniciarSesion = onIniciarSesion,
        onCrearCuenta = onCrearCuenta,
        onCerrarSesion = viewModel::cerrarSesion,
    )
}

@Composable
private fun PerfilContenido(
    estado: PerfilUiState,
    onIniciarSesion: () -> Unit,
    onCrearCuenta: () -> Unit,
    onCerrarSesion: () -> Unit,
) {
    PantallaPestana {
        when {
            !estado.listo -> Unit
            estado.nombre == null -> InvitacionCuenta(
                icono = Icons.Outlined.AccountCircle,
                titulo = "Todavía no iniciaste sesión",
                texto = "Con una cuenta podés hacer el test vocacional, guardar carreras " +
                    "favoritas y pedir información a los institutos.",
                onIniciarSesion = onIniciarSesion,
                onCrearCuenta = onCrearCuenta,
            )
            else -> TarjetaUsuario(estado, onCerrarSesion)
        }
    }
}

@Composable
private fun TarjetaUsuario(estado: PerfilUiState, onCerrarSesion: () -> Unit) {
    val nombre = estado.nombre.orEmpty()
    TarjetaEstuGuia(grande = true, modifier = Modifier.widthIn(max = 448.dp).fillMaxWidth()) {
        Column(Modifier.padding(24.dp)) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Box(
                    modifier = Modifier.size(56.dp).background(DegradePrincipal, CircleShape),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        nombre.trim().firstOrNull()?.uppercase() ?: "?",
                        style = MaterialTheme.typography.titleLarge,
                        color = Color.White,
                    )
                }
                Column(Modifier.weight(1f)) {
                    Text(
                        nombre,
                        style = MaterialTheme.typography.titleLarge,
                        color = EstuColores.Slate900,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text(
                        estado.email,
                        style = MaterialTheme.typography.bodyMedium,
                        color = EstuColores.Slate500,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
            Spacer(Modifier.height(24.dp))
            if (estado.cerrandoSesion) {
                Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(color = EstuColores.Brand600, modifier = Modifier.size(28.dp))
                }
            } else {
                BotonSecundario(
                    texto = "Cerrar sesión",
                    onClick = onCerrarSesion,
                    icono = Icons.AutoMirrored.Outlined.Logout,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}

@Preview(showBackground = true, heightDp = 600)
@Composable
private fun PerfilLogueadaPreview() {
    EstuGuiaTheme {
        PerfilContenido(
            estado = PerfilUiState(listo = true, nombre = "Ana Pérez", email = "ana@ejemplo.com"),
            onIniciarSesion = {},
            onCrearCuenta = {},
            onCerrarSesion = {},
        )
    }
}

@Preview(showBackground = true, heightDp = 600)
@Composable
private fun PerfilInvitadaPreview() {
    EstuGuiaTheme {
        PerfilContenido(
            estado = PerfilUiState(listo = true),
            onIniciarSesion = {},
            onCrearCuenta = {},
            onCerrarSesion = {},
        )
    }
}
