package ar.com.estuguia.ui.componentes

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import ar.com.estuguia.ui.theme.EstuColores
import ar.com.estuguia.ui.theme.EstuGuiaTheme
import ar.com.estuguia.ui.theme.Inter
import ar.com.estuguia.ui.theme.PlusJakartaSans

/** Un apartado del documento; sin título si es la introducción. */
data class SeccionLegal(val titulo: String?, val texto: String)

/**
 * Textos legales de la web (`templates/web/terminos.html` y
 * `privacidad.html`). Si cambian allá, hay que cambiarlos acá.
 */
enum class DocumentoLegal(val titulo: String, val secciones: List<SeccionLegal>) {
    Terminos(
        "Términos y Condiciones",
        listOf(
            SeccionLegal(
                "1. Quiénes pueden usar ESTUGUIA",
                "La plataforma está dirigida a personas mayores de 18 años. Al registrarte declarás tener " +
                    "18 años cumplidos. Si se detecta una cuenta de una persona menor de edad, se da de baja " +
                    "y se eliminan sus datos.",
            ),
            SeccionLegal(
                "2. Información de institutos y carreras",
                "El equipo de ESTUGUIA carga y verifica la información a partir de fuentes públicas " +
                    "oficiales y de lo que informan los institutos. Cada ficha muestra la fuente y la fecha " +
                    "de la última verificación. Antes de inscribirte, confirmá los datos con el instituto.",
            ),
            SeccionLegal(
                "3. Test vocacional",
                "El test es una orientación inicial y no reemplaza el acompañamiento de un/a profesional. " +
                    "La devolución generada con inteligencia artificial no modifica el puntaje del test.",
            ),
            SeccionLegal(
                "4. Solicitudes de información",
                "Solo enviamos tus datos a un instituto cuando lo pedís expresamente. Podés revocar ese " +
                    "consentimiento en cualquier momento.",
            ),
        ),
    ),
    Privacidad(
        "Política de privacidad",
        listOf(
            SeccionLegal(
                null,
                "El tratamiento de tus datos personales se ajusta a la Ley 25.326 de Protección de los " +
                    "Datos Personales.",
            ),
            SeccionLegal(
                "Qué datos guardamos",
                "Tu nombre, email, zona y áreas de interés; tus carreras favoritas; los resultados de tu " +
                    "test vocacional; y las solicitudes de información que hagas.",
            ),
            SeccionLegal(
                "Con quién los compartimos",
                "Solo con los institutos a los que vos les pedís información, con tu consentimiento " +
                    "expreso, informado y revocable. Compartimos lo mínimo: nombre, medio de contacto y " +
                    "carrera de interés.",
            ),
            SeccionLegal(
                "Tus derechos",
                "Podés acceder a tus datos, rectificarlos, revocar consentimientos y eliminar tu cuenta. " +
                    "Para consultas, escribinos a soporte@estuguia.com.",
            ),
        ),
    ),
}

/** El documento completo en una ventana dentro de la app, con scroll. */
@Composable
fun ModalLegal(documento: DocumentoLegal, onCerrar: () -> Unit) {
    AlertDialog(
        onDismissRequest = onCerrar,
        containerColor = Color.White,
        title = {
            Text(
                documento.titulo,
                style = TextStyle(
                    fontFamily = PlusJakartaSans,
                    fontWeight = FontWeight.ExtraBold,
                    fontSize = 20.sp,
                    lineHeight = 26.sp,
                ),
                color = EstuColores.Slate900,
            )
        },
        text = {
            Column(
                Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                documento.secciones.forEach { seccion ->
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        if (seccion.titulo != null) {
                            Text(
                                seccion.titulo,
                                style = estiloLegal(14, FontWeight.Bold),
                                color = EstuColores.Brand900,
                                modifier = Modifier.semantics { heading() },
                            )
                        }
                        Text(seccion.texto, style = estiloLegal(14), color = EstuColores.Slate600)
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onCerrar) {
                Text("Cerrar", style = estiloLegal(14, FontWeight.SemiBold), color = EstuColores.Brand600)
            }
        },
    )
}

private fun estiloLegal(tamanio: Int, peso: FontWeight = FontWeight.Normal) =
    TextStyle(fontFamily = Inter, fontWeight = peso, fontSize = tamanio.sp, lineHeight = (tamanio * 1.6).sp)

@Preview
@Composable
private fun ModalLegalPreview() {
    EstuGuiaTheme { ModalLegal(DocumentoLegal.Terminos, onCerrar = {}) }
}
