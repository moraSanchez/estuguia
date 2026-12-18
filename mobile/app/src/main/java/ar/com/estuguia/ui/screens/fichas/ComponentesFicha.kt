package ar.com.estuguia.ui.screens.fichas

import android.content.Context
import android.content.Intent
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextLinkStyles
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withLink
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import ar.com.estuguia.data.model.InstitutoContacto
import ar.com.estuguia.data.model.LeadResumen
import ar.com.estuguia.ui.componentes.FormaBoton
import ar.com.estuguia.ui.componentes.FormaCaja
import ar.com.estuguia.ui.componentes.SubtituloFicha
import ar.com.estuguia.ui.componentes.TarjetaFicha
import ar.com.estuguia.ui.componentes.TituloSeccionFicha
import ar.com.estuguia.ui.formato.fechaCorta
import ar.com.estuguia.ui.formato.plural
import ar.com.estuguia.ui.navigation.Navegacion
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.Inter

internal fun estiloFicha(tamanio: Int, peso: FontWeight = FontWeight.Medium, alto: Float = 1.5f) =
    TextStyle(fontFamily = Inter, fontWeight = peso, fontSize = tamanio.sp, lineHeight = (tamanio * alto).sp)

/** "Compartir" de `ficha.js`: abre el menú de compartir del sistema. */
internal fun compartir(contexto: Context, titulo: String, url: String) {
    val envio = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_SUBJECT, titulo)
        putExtra(Intent.EXTRA_TEXT, url)
    }
    contexto.startActivity(Intent.createChooser(envio, null))
}

/** Botón chico gris de la cabecera (`p-2 px-3 rounded-xl text-xs font-bold`). */
@Composable
internal fun BotonCabecera(
    texto: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    icono: (@Composable () -> Unit)? = null,
    fondo: Color = EstuColores.Gray50,
    borde: Color = EstuColores.Gray200,
    colorTexto: Color = EstuColores.Gray600,
    habilitado: Boolean = true,
) {
    Surface(
        onClick = onClick,
        enabled = habilitado,
        shape = FormaBoton,
        color = fondo,
        contentColor = colorTexto,
        modifier = modifier.border(1.dp, borde, FormaBoton),
    ) {
        Row(
            Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            icono?.invoke()
            Text(texto, style = estiloFicha(12, FontWeight.Bold))
        }
    }
}

/** Guardar / Guardada de la ficha de carrera. */
@Composable
internal fun BotonGuardar(guardada: Boolean, ocupado: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier) {
    BotonCabecera(
        texto = if (guardada) "Guardada" else "Guardar",
        onClick = onClick,
        habilitado = !ocupado,
        modifier = modifier,
        fondo = if (guardada) EstuColores.Rose50 else EstuColores.Gray50,
        borde = if (guardada) EstuColores.Rose200 else EstuColores.Gray200,
        colorTexto = if (guardada) EstuColores.Rose600 else EstuColores.Gray600,
        icono = {
            if (ocupado) {
                CircularProgressIndicator(Modifier.size(14.dp), color = EstuColores.Rose600, strokeWidth = 2.dp)
            } else {
                Icon(
                    if (guardada) Icons.Filled.Favorite else Icons.Outlined.FavoriteBorder,
                    contentDescription = null,
                    modifier = Modifier.size(14.dp),
                )
            }
        },
    )
}

/** Caja gris de una sede u oferta (`p-3 bg-gray-50 rounded-2xl border-gray-200`). */
@Composable
internal fun CajaGris(modifier: Modifier = Modifier, contenido: @Composable () -> Unit) {
    Column(
        modifier
            .fillMaxWidth()
            .background(EstuColores.Gray50, FormaCaja)
            .border(1.dp, EstuColores.Gray200, FormaCaja)
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) { contenido() }
}

/** Dato con etiqueta chica (`text-[10px] uppercase` + `text-sm font-bold`). */
@Composable
internal fun DatoFicha(etiqueta: String, valor: String, detalle: String? = null) {
    Column {
        Text(
            etiqueta.uppercase(),
            style = estiloFicha(10, FontWeight.Bold).copy(letterSpacing = 0.5.sp),
            color = EstuColores.Gray400,
        )
        Text(valor, style = estiloFicha(14, FontWeight.Bold), color = EstuColores.Gray700, modifier = Modifier.padding(top = 2.dp))
        if (detalle != null) Text(detalle, style = estiloFicha(11), color = EstuColores.Gray400)
    }
}

/**
 * `parciales/contacto_instituto.html`. Con [carrera] (ficha de carrera)
 * muestra el formulario o la solicitud ya hecha; sin carrera, el aviso de
 * elegir una.
 */
@Composable
internal fun ContactoInstituto(
    instituto: InstitutoContacto,
    aceptaLeads: Boolean,
    navegacion: Navegacion,
    carrera: FormularioSolicitud? = null,
) {
    val uri = LocalUriHandler.current
    val abrir: (String) -> Unit = { url -> runCatching { uri.openUri(url) } }
    TarjetaFicha {
        TituloSeccionFicha("Contacto del instituto")
        if (aceptaLeads) {
            Column(
                Modifier
                    .padding(top = 16.dp)
                    .fillMaxWidth()
                    .background(EstuColores.Emerald50.copy(alpha = 0.7f), FormaCaja)
                    .border(1.dp, EstuColores.Emerald200, FormaCaja)
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text(
                    "🤝 Instituto con convenio: puede contactarte si se lo pedís.",
                    style = estiloFicha(11, FontWeight.SemiBold),
                    color = EstuColores.Emerald800,
                )
                when {
                    carrera == null -> Text(
                        "Elegí una carrera para pedirle información.",
                        style = estiloFicha(12, FontWeight.Normal),
                        color = EstuColores.Emerald800,
                    )
                    carrera.leadActivo != null -> SolicitudHecha(carrera.leadActivo, navegacion)
                    else -> Formulario(instituto.nombre, carrera)
                }
            }
        }
        Column(Modifier.padding(top = 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            val enlace = estiloFicha(12, FontWeight.Bold)
            if (instituto.sitioWeb.isNotBlank()) {
                Text(
                    "🌐 Sitio web oficial",
                    style = enlace,
                    color = EstuColores.Brand600,
                    modifier = Modifier.clickable { abrir(instituto.sitioWeb) },
                )
            }
            if (instituto.emailContacto.isNotBlank()) {
                Text(
                    "✉️ ${instituto.emailContacto}",
                    style = enlace,
                    color = EstuColores.Brand600,
                    modifier = Modifier.clickable { abrir("mailto:${instituto.emailContacto}") },
                )
            }
            if (instituto.telefono.isNotBlank()) {
                Text("📞 ${instituto.telefono}", style = estiloFicha(12), color = EstuColores.Gray600)
            }
            instituto.redesSociales.forEach { (red, url) ->
                Text(
                    "🔗 ${red.replaceFirstChar { it.uppercase() }}",
                    style = enlace,
                    color = EstuColores.Brand600,
                    modifier = Modifier.clickable { abrir(url) },
                )
            }
            if (!instituto.tieneContacto) {
                Text(
                    "Todavía no tenemos canales de contacto verificados.",
                    style = estiloFicha(12),
                    color = EstuColores.Gray400,
                )
            }
        }
    }
}

/** Estado del formulario de solicitud que maneja la ficha de carrera. */
internal class FormularioSolicitud(
    val leadActivo: LeadResumen?,
    val consulta: String,
    val consentimiento: Boolean,
    val enviando: Boolean,
    val onConsulta: (String) -> Unit,
    val onConsentimiento: (Boolean) -> Unit,
    val onEnviar: () -> Unit,
)

@Composable
private fun SolicitudHecha(lead: LeadResumen, navegacion: Navegacion) {
    val estiloEnlace = TextLinkStyles(
        SpanStyle(fontWeight = FontWeight.Bold, textDecoration = TextDecoration.Underline),
    )
    Text(
        buildAnnotatedString {
            append("Ya pediste información el ${fechaCorta(lead.consentimientoEn)}. Seguí la conversación en ")
            withLink(LinkAnnotation.Clickable("consultas", estiloEnlace) { navegacion.consulta(lead.id) }) {
                append("Mis consultas")
            }
            append("; podés revocar el permiso desde ")
            withLink(LinkAnnotation.Clickable("favoritos", estiloEnlace) { navegacion.favoritos() }) {
                append("Mis favoritos")
            }
            append(".")
        },
        style = estiloFicha(12, FontWeight.Normal),
        color = EstuColores.Emerald800,
    )
}

@Composable
private fun Formulario(instituto: String, formulario: FormularioSolicitud) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            buildAnnotatedString {
                append("Tu consulta ")
                withStyle(SpanStyle(fontWeight = FontWeight.Normal, color = EstuColores.Emerald700)) {
                    append("(opcional)")
                }
            },
            style = estiloFicha(11, FontWeight.SemiBold),
            color = EstuColores.Emerald900,
        )
        BasicTextField(
            value = formulario.consulta,
            onValueChange = formulario.onConsulta,
            enabled = !formulario.enviando,
            textStyle = estiloFicha(14, FontWeight.Normal).copy(color = EstuColores.Slate800),
            cursorBrush = SolidColor(EstuColores.Emerald600),
            minLines = 3,
            modifier = Modifier
                .fillMaxWidth()
                .background(Color.White, FormaBoton)
                .border(1.dp, EstuColores.Emerald200, FormaBoton)
                .padding(horizontal = 12.dp, vertical = 8.dp),
            decorationBox = { campo ->
                if (formulario.consulta.isEmpty()) {
                    Text(
                        "Ej.: ¿Hay cupo para el turno noche? ¿Cuándo abren las inscripciones?",
                        style = estiloFicha(14, FontWeight.Normal),
                        color = EstuColores.Slate400,
                    )
                }
                campo()
            },
        )
        Row(
            Modifier
                .clip(FormaBoton)
                .toggleable(
                    value = formulario.consentimiento,
                    enabled = !formulario.enviando,
                    role = Role.Checkbox,
                    onValueChange = formulario.onConsentimiento,
                ),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Checkbox(
                checked = formulario.consentimiento,
                onCheckedChange = null,
                colors = CheckboxDefaults.colors(
                    checkedColor = EstuColores.Emerald600,
                    uncheckedColor = EstuColores.Gray300,
                ),
                modifier = Modifier.padding(top = 2.dp).size(16.dp),
            )
            Text(
                "Autorizo a ESTUGUIA a compartir mi nombre y correo con $instituto para que me contacte sobre " +
                    "esta carrera. Las respuestas me llegan a «Mis consultas». Puedo revocar este permiso " +
                    "cuando quiera.",
                style = estiloFicha(11, FontWeight.Normal, 1.375f),
                color = EstuColores.Gray700,
            )
        }
        // El consentimiento es obligatorio (`required` en la web).
        val activo = formulario.consentimiento && !formulario.enviando
        Surface(
            onClick = formulario.onEnviar,
            enabled = activo,
            shape = FormaBoton,
            color = EstuColores.Emerald600,
            contentColor = Color.White,
            modifier = Modifier.fillMaxWidth().alpha(if (formulario.consentimiento) 1f else 0.4f),
        ) {
            Row(
                Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                if (formulario.enviando) {
                    CircularProgressIndicator(Modifier.size(14.dp), color = Color.White, strokeWidth = 2.dp)
                }
                Text("Solicitar información", style = estiloFicha(12, FontWeight.Bold), textAlign = TextAlign.Center)
            }
        }
    }
}

/**
 * `parciales/indicador_interes.html`. Con [siempre] (ficha del instituto)
 * muestra el total aunque sea 0; la de carrera respeta el umbral.
 */
@Composable
internal fun IndicadorInteres(
    titulo: String,
    texto: String,
    interesados: Int?,
    umbral: Int,
    siempre: Boolean = false,
) {
    TarjetaFicha {
        SubtituloFicha(titulo)
        if (interesados != null && (interesados > 0 || siempre)) {
            Row(
                Modifier.padding(top = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Icon(Icons.Outlined.FavoriteBorder, null, tint = EstuColores.Rose500, modifier = Modifier.size(16.dp))
                Text(
                    "$interesados ${plural(interesados, "estudiante")} $texto",
                    style = estiloFicha(14, FontWeight.Bold),
                    color = EstuColores.Gray800,
                )
            }
        } else {
            Text(
                "Todavía no hay suficientes datos para mostrar este indicador. Lo mostramos cuando hay al " +
                    "menos $umbral personas interesadas, para cuidar su privacidad.",
                style = estiloFicha(12, FontWeight.Normal),
                color = EstuColores.Gray500,
                modifier = Modifier.padding(top = 8.dp),
            )
        }
    }
}
