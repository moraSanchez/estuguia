package ar.com.estuguia.ui.navigation

import android.graphics.Bitmap
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import ar.com.estuguia.data.model.PerfilResumen
import ar.com.estuguia.ui.componentes.AvatarUsuario
import ar.com.estuguia.ui.componentes.LogoEstuGuia
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter

/** Sección de la app abierta, para marcar el botón de la barra superior. */
enum class SeccionCuenta { Consultas, Favoritos, Perfil }

/**
 * Barra superior de `parciales/nav.html`. Invitada: "Ingresar". Con
 * sesión: Mis consultas (con las no leídas), Mis favoritos, el avatar
 * (y el nombre en pantallas anchas, como `sm:inline`) y "Salir".
 */
@Composable
fun BarraSuperior(
    logueada: Boolean,
    perfil: PerfilResumen?,
    foto: Bitmap?,
    nombreGuardado: String?,
    seccion: SeccionCuenta?,
    onLogo: () -> Unit,
    onIngresar: () -> Unit,
    onConsultas: () -> Unit,
    onFavoritos: () -> Unit,
    onPerfil: () -> Unit,
    onSalir: () -> Unit,
) {
    Column(Modifier.background(Color.White.copy(alpha = 0.94f))) {
        Row(
            modifier = Modifier
                .statusBarsPadding()
                .fillMaxWidth()
                .heightIn(min = 64.dp)
                .padding(horizontal = 16.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            // En celulares angostos se achica para entrar en una línea.
            val angosta = LocalConfiguration.current.screenWidthDp < 380
            Box(Modifier.weight(1f)) {
                LogoEstuGuia(
                    modifier = Modifier.clip(RoundedCornerShape(4.dp)).clickable(onClick = onLogo),
                    tamanioIsotipo = if (angosta) 32.dp else 36.dp,
                    tamanioTexto = if (angosta) 18.sp else 20.sp,
                )
            }
            if (logueada) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    val sinLeer = perfil?.consultasSinLeer ?: 0
                    BotonRedondo(
                        icono = Icons.Outlined.ChatBubbleOutline,
                        descripcion = "Mis consultas" + if (sinLeer > 0) " ($sinLeer sin leer)" else "",
                        activo = seccion == SeccionCuenta.Consultas,
                        colorActivo = EstuColores.Brand600,
                        anillo = EstuColores.Brand200,
                        contador = sinLeer,
                        onClick = onConsultas,
                    )
                    BotonRedondo(
                        icono = Icons.Outlined.FavoriteBorder,
                        descripcion = "Mis favoritos",
                        activo = seccion == SeccionCuenta.Favoritos,
                        colorActivo = EstuColores.Rose500,
                        anillo = EstuColores.Rose200,
                        onClick = onFavoritos,
                    )
                    BotonPerfil(
                        nombre = perfil?.nombreParaMostrar ?: nombreGuardado.orEmpty(),
                        iniciales = perfil?.iniciales ?: inicialesDe(nombreGuardado),
                        foto = foto,
                        activo = seccion == SeccionCuenta.Perfil,
                        onClick = onPerfil,
                    )
                    Text(
                        "Salir",
                        style = estiloNav,
                        color = EstuColores.Slate600,
                        modifier = Modifier
                            .clip(CircleShape)
                            .clickable(onClick = onSalir)
                            .padding(horizontal = 10.dp, vertical = 10.dp),
                    )
                }
            } else {
                Surface(
                    onClick = onIngresar,
                    shape = CircleShape,
                    color = Color.White,
                    border = BorderStroke(1.dp, Color.White.copy(alpha = 0.8f)),
                    modifier = Modifier.shadow(1.dp, CircleShape),
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Box(Modifier.size(8.dp).background(EstuColores.Brand500, CircleShape))
                        Text("Ingresar", style = estiloNav, color = EstuColores.Slate800)
                    }
                }
            }
        }
        HorizontalDivider(color = EstuColores.Slate200.copy(alpha = 0.7f))
    }
}

private val estiloNav = TextStyle(fontFamily = Inter, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)

/** Iniciales a partir del nombre guardado, hasta que llega el perfil. */
private fun inicialesDe(nombre: String?): String =
    nombre.orEmpty().split(Regex("\\s+")).filter { it.isNotEmpty() }.take(2)
        .joinToString("") { it.take(1).uppercase() }

@Composable
private fun BotonRedondo(
    icono: ImageVector,
    descripcion: String,
    activo: Boolean,
    colorActivo: Color,
    anillo: Color,
    onClick: () -> Unit,
    contador: Int = 0,
) {
    Box {
        Box(
            modifier = Modifier
                .size(40.dp)
                .then(if (activo) Modifier.border(2.dp, anillo, CircleShape) else Modifier)
                .shadow(1.dp, CircleShape)
                .background(Color.White, CircleShape)
                .clip(CircleShape)
                .clickable(onClick = onClick)
                .semantics { contentDescription = descripcion },
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                icono,
                contentDescription = null,
                tint = if (activo) colorActivo else EstuColores.Slate600,
                modifier = Modifier.size(16.dp),
            )
        }
        if (contador > 0) {
            Text(
                contador.toString(),
                style = TextStyle(fontFamily = Inter, fontWeight = FontWeight.Bold, fontSize = 10.sp, lineHeight = 14.sp),
                color = Color.White,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .offset(x = 2.dp, y = (-2).dp)
                    .border(2.dp, Color.White, CircleShape)
                    .background(EstuColores.Rose500, CircleShape)
                    .widthIn(min = 18.dp)
                    .padding(horizontal = 4.dp, vertical = 2.dp),
            )
        }
    }
}

@Composable
private fun BotonPerfil(
    nombre: String,
    iniciales: String,
    foto: Bitmap?,
    activo: Boolean,
    onClick: () -> Unit,
) {
    // Como `sm:inline`: el nombre aparece desde 640dp de ancho.
    val conNombre = LocalConfiguration.current.screenWidthDp >= 640
    Row(
        modifier = Modifier
            .then(if (activo) Modifier.border(2.dp, EstuColores.Brand200, CircleShape) else Modifier)
            .shadow(1.dp, CircleShape)
            .background(Color.White, CircleShape)
            .clip(CircleShape)
            .clickable(onClick = onClick)
            .semantics { contentDescription = "Mi perfil: $nombre" }
            .padding(start = 6.dp, end = if (conNombre) 16.dp else 6.dp, top = 6.dp, bottom = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        AvatarUsuario(foto, iniciales, tamanio = 28.dp, tamanioTexto = 11.sp)
        if (conNombre) {
            Text(
                nombre,
                style = estiloNav,
                color = EstuColores.Slate800,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.widthIn(max = 144.dp),
            )
        }
    }
}
