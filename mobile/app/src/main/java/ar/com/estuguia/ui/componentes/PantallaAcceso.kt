package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import ar.com.estuguia.ui.theme.EstiloEtiquetaChica
import ar.com.estuguia.ui.theme.EstuColores

/** Pestaña elegida en las pantallas de acceso. */
enum class PestanaAcceso { IniciarSesion, Registrarse }

/**
 * Marco común del login y el registro, como `cuenta/ingresar.html`:
 * tarjeta centrada sobre el fondo "cielo", isotipo, título, pestañas
 * segmentadas y, debajo del formulario, la opción de explorar sin cuenta.
 */
@Composable
fun PantallaAcceso(
    titulo: String,
    subtitulo: String,
    pestana: PestanaAcceso,
    onIniciarSesion: () -> Unit,
    onRegistrarse: () -> Unit,
    onExplorarSinCuenta: () -> Unit,
    habilitado: Boolean = true,
    formulario: @Composable ColumnScope.() -> Unit,
) {
    Box(Modifier.fillMaxSize().background(Color.White)) {
        Box(
            Modifier
                .fillMaxWidth()
                .height(320.dp)
                .alpha(0.7f)
                .fondoCielo(),
        )
        Column(
            modifier = Modifier
                .fillMaxSize()
                .systemBarsPadding()
                .imePadding()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 40.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            TarjetaEstuGuia(grande = true, modifier = Modifier.widthIn(max = 448.dp).fillMaxWidth()) {
                Column(
                    modifier = Modifier.padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Isotipo(tamanio = 48.dp)
                    Spacer(Modifier.height(16.dp))
                    Text(
                        titulo,
                        style = MaterialTheme.typography.headlineSmall,
                        color = EstuColores.Slate900,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        subtitulo,
                        style = MaterialTheme.typography.bodyMedium,
                        color = EstuColores.Slate500,
                        textAlign = TextAlign.Center,
                    )
                    Spacer(Modifier.height(24.dp))
                    PestanasSegmentadas(
                        opciones = listOf(
                            "Iniciar sesión" to onIniciarSesion.takeIf { habilitado },
                            "Registrarse" to onRegistrarse.takeIf { habilitado },
                        ),
                        elegida = pestana.ordinal,
                    )
                    Spacer(Modifier.height(24.dp))

                    formulario()

                    Separador()
                    BotonSecundario(
                        texto = "Explorar sin cuenta",
                        onClick = onExplorarSinCuenta,
                        icono = Icons.Outlined.Explore,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "Podés buscar carreras sin registrarte.",
                        style = MaterialTheme.typography.bodySmall,
                        color = EstuColores.Slate500,
                        textAlign = TextAlign.Center,
                    )
                }
            }
        }
    }
}

/** Línea con "o" en el medio, como el separador de Google en la web. */
@Composable
private fun Separador() {
    Row(
        modifier = Modifier.fillMaxWidth().padding(vertical = 20.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        HorizontalDivider(Modifier.weight(1f), color = EstuColores.Slate200)
        Text(
            "O",
            style = EstiloEtiquetaChica,
            color = EstuColores.Slate400,
            modifier = Modifier.padding(horizontal = 12.dp),
        )
        HorizontalDivider(Modifier.weight(1f), color = EstuColores.Slate200)
    }
}
