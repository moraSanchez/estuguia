package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.Forum
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Mail
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material.icons.outlined.PersonAdd
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import ar.com.estuguia.data.api.UrlsWeb
import ar.com.estuguia.ui.navigation.LocalNavegacion
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter
import java.time.LocalDate

/** Pie de página de la web (`parciales/footer.html`). */
@Composable
fun PiePagina(modifier: Modifier = Modifier) {
    val navegacion = LocalNavegacion.current
    val uri = LocalUriHandler.current
    val abrir: (String) -> Unit = { url -> runCatching { uri.openUri(url) } }

    Column(modifier.fillMaxWidth().background(Color.White)) {
        HorizontalDivider(color = EstuColores.Slate100)
        Box(
            Modifier
                .fillMaxWidth()
                .height(4.dp)
                .background(
                    Brush.horizontalGradient(
                        listOf(EstuColores.Brand600, EstuColores.Indigo600, EstuColores.Brand400),
                    ),
                ),
        )
        Column(
            Modifier.padding(start = 16.dp, end = 16.dp, top = 48.dp, bottom = 32.dp),
            verticalArrangement = Arrangement.spacedBy(32.dp),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
                LogoEstuGuia()
                Text(
                    "Te ayudamos a elegir una carrera terciaria en CABA y GBA con información " +
                        "verificada en la fuente oficial de cada instituto.",
                    style = estiloPie(14),
                    color = EstuColores.Slate500,
                )
                Row(
                    modifier = Modifier
                        .background(EstuColores.Indigo50, CircleShape)
                        .padding(horizontal = 12.dp, vertical = 6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Icon(Icons.Outlined.Place, null, tint = EstuColores.Indigo600, modifier = Modifier.size(14.dp))
                    Text(
                        "CABA y GBA, Argentina",
                        style = estiloPie(12, FontWeight.SemiBold),
                        color = EstuColores.Indigo600,
                    )
                }
            }
            ColumnaPie("Explorar") {
                EnlacePie(Icons.Outlined.Search, "Explorar carreras") { navegacion.buscar() }
                EnlacePie(Icons.Outlined.Explore, "Test vocacional") { navegacion.test() }
                EnlacePie(Icons.Outlined.Forum, "Comunidad") { navegacion.comunidad() }
                if (navegacion.logueada) {
                    EnlacePie(Icons.Outlined.Person, "Mi perfil") { navegacion.perfil() }
                } else {
                    EnlacePie(Icons.Outlined.PersonAdd, "Crear cuenta") { navegacion.registrarse() }
                }
            }
            ColumnaPie("Legal y contacto") {
                EnlacePie(Icons.Outlined.Description, "Términos y Condiciones") { abrir(UrlsWeb.terminos()) }
                EnlacePie(Icons.Outlined.Shield, "Política de privacidad") { abrir(UrlsWeb.privacidad()) }
                val correo = navegacion.contactoEmail
                if (correo.isNotBlank()) {
                    EnlacePie(Icons.Outlined.Mail, correo) { abrir("mailto:$correo") }
                }
            }
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(EstuColores.Slate50, FormaCaja)
                    .padding(16.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Icon(Icons.Outlined.Info, null, tint = EstuColores.Slate400, modifier = Modifier.size(16.dp))
                Text(
                    buildAnnotatedString {
                        append(
                            "El equipo de EstuGuía carga y verifica la información a partir de fuentes " +
                                "públicas oficiales y de lo que informan los institutos; cada ficha muestra " +
                                "la fuente y la fecha de la última verificación. Los convenios no compran " +
                                "posiciones en los resultados. Antes de inscribirte, confirmá los datos con " +
                                "el instituto. Protección de datos personales conforme a la ",
                        )
                        withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append("Ley 25.326") }
                        append(". Uso exclusivo para mayores de 18 años.")
                    },
                    style = estiloPie(12),
                    color = EstuColores.Slate500,
                )
            }
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                HorizontalDivider(color = EstuColores.Slate100)
                Spacer(Modifier.height(12.dp))
                Text(
                    "© ${LocalDate.now().year} EstuGuía. Hecho en Argentina.",
                    style = estiloPie(12),
                    color = EstuColores.Slate400,
                )
                Text("Información verificada en fuentes oficiales.", style = estiloPie(12), color = EstuColores.Slate400)
            }
        }
    }
}

private fun estiloPie(tamanio: Int, peso: FontWeight = FontWeight.Normal) =
    TextStyle(fontFamily = Inter, fontWeight = peso, fontSize = tamanio.sp, lineHeight = (tamanio * 1.5).sp)

@Composable
private fun ColumnaPie(titulo: String, enlaces: @Composable () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(
            titulo.uppercase(),
            style = estiloPie(12, FontWeight.Bold).copy(letterSpacing = 0.6.sp),
            color = EstuColores.Slate400,
            modifier = Modifier.padding(bottom = 6.dp),
        )
        enlaces()
    }
}

@Composable
private fun EnlacePie(icono: ImageVector, texto: String, onClick: () -> Unit) {
    Row(
        modifier = Modifier.clickable(onClick = onClick).padding(vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(icono, null, tint = EstuColores.Slate600, modifier = Modifier.size(16.dp))
        Text(texto, style = estiloPie(14), color = EstuColores.Slate600)
    }
}
