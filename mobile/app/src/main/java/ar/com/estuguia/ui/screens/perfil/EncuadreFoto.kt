package ar.com.estuguia.ui.screens.perfil

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ZoomIn
import androidx.compose.material.icons.outlined.ZoomOut
import androidx.compose.material3.Icon
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.screens.favoritos.estiloDisplay
import ar.com.estuguia.ui.theme.EstuColores
import java.io.ByteArrayOutputStream
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

// ---------------------------------------------------------------------
// Encuadre de la foto de perfil (`parciales/dialogo_foto.html` y
// `static/web/js/perfil.js`): la imagen cubre el círculo, se arrastra y
// se le hace zoom; lo que queda dentro se guarda en 512 × 512.
// ---------------------------------------------------------------------

const val ZOOM_MINIMO = 1f
const val ZOOM_MAXIMO = 4f

/** El servidor la reduce a 256 (`LADO_FINAL` de `perfil.js`). */
const val LADO_FINAL_FOTO = 512

/** Lado máximo de la imagen que se muestra para encuadrar (alcanza de sobra para 512). */
private const val LADO_MAXIMO_ENCUADRE = 2048

const val FOTO_FORMATO_NO_ADMITIDO = "Formato no admitido. Subí una foto JPG, PNG, WebP o GIF."
val FORMATOS_FOTO = setOf("image/jpeg", "image/png", "image/webp", "image/gif")

/**
 * [centroX] y [centroY]: el punto de la imagen (en sus píxeles) que queda
 * en el centro del círculo, como `centro` de `perfil.js`.
 */
data class Encuadre(val centroX: Float, val centroY: Float, val zoom: Float = ZOOM_MINIMO) {
    companion object {
        fun inicial(ancho: Int, alto: Int) = Encuadre(ancho / 2f, alto / 2f)
    }
}

/** Píxeles de pantalla por cada píxel de la imagen (`escala()`). */
fun escalaEncuadre(lado: Float, ancho: Int, alto: Int, zoom: Float): Float =
    lado / min(ancho, alto) * zoom.coerceIn(ZOOM_MINIMO, ZOOM_MAXIMO)

/** El centro se limita para que la imagen siempre cubra el círculo (`dibujar()`). */
fun limitarEncuadre(encuadre: Encuadre, lado: Float, ancho: Int, alto: Int): Encuadre {
    val zoom = encuadre.zoom.coerceIn(ZOOM_MINIMO, ZOOM_MAXIMO)
    val mitad = lado / 2f / escalaEncuadre(lado, ancho, alto, zoom)
    fun limitar(valor: Float, largo: Int) = if (largo - mitad < mitad) largo / 2f else valor.coerceIn(mitad, largo - mitad)
    return Encuadre(limitar(encuadre.centroX, ancho), limitar(encuadre.centroY, alto), zoom)
}

/** Arrastrar [dx], [dy] píxeles de pantalla (`mover()`). */
fun moverEncuadre(encuadre: Encuadre, dx: Float, dy: Float, lado: Float, ancho: Int, alto: Int): Encuadre {
    val escala = escalaEncuadre(lado, ancho, alto, encuadre.zoom)
    return limitarEncuadre(
        encuadre.copy(centroX = encuadre.centroX - dx / escala, centroY = encuadre.centroY - dy / escala),
        lado, ancho, alto,
    )
}

/** Cuadrado de la imagen que queda dentro del círculo, en sus píxeles. */
data class RegionFoto(val izquierda: Int, val arriba: Int, val lado: Int)

fun regionEncuadre(encuadre: Encuadre, lado: Float, ancho: Int, alto: Int): RegionFoto {
    val limitado = limitarEncuadre(encuadre, lado, ancho, alto)
    val ladoImagen = (lado / escalaEncuadre(lado, ancho, alto, limitado.zoom)).roundToInt()
        .coerceIn(1, min(ancho, alto))
    val izquierda = (limitado.centroX - ladoImagen / 2f).roundToInt().coerceIn(0, ancho - ladoImagen)
    val arriba = (limitado.centroY - ladoImagen / 2f).roundToInt().coerceIn(0, alto - ladoImagen)
    return RegionFoto(izquierda, arriba, ladoImagen)
}

/**
 * Decodifica la foto elegida para encuadrarla: achicada a lo sumo a
 * [LADO_MAXIMO_ENCUADRE] y derecha según su EXIF (las de la cámara vienen
 * giradas). Null si no es una imagen.
 */
fun imagenParaEncuadrar(bytes: ByteArray): Bitmap? {
    val medidas = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, medidas)
    if (medidas.outWidth <= 0 || medidas.outHeight <= 0) return null
    var muestra = 1
    while (max(medidas.outWidth, medidas.outHeight) / (muestra * 2) >= LADO_MAXIMO_ENCUADRE) muestra *= 2
    val imagen = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply { inSampleSize = muestra })
        ?: return null
    val orientacion = runCatching {
        ExifInterface(bytes.inputStream()).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)
    }.getOrDefault(ExifInterface.ORIENTATION_NORMAL)
    val giro = Matrix()
    when (orientacion) {
        ExifInterface.ORIENTATION_ROTATE_90 -> giro.postRotate(90f)
        ExifInterface.ORIENTATION_ROTATE_180 -> giro.postRotate(180f)
        ExifInterface.ORIENTATION_ROTATE_270 -> giro.postRotate(270f)
        ExifInterface.ORIENTATION_FLIP_HORIZONTAL -> giro.postScale(-1f, 1f)
        ExifInterface.ORIENTATION_FLIP_VERTICAL -> giro.postScale(1f, -1f)
        ExifInterface.ORIENTATION_TRANSPOSE -> giro.apply { postRotate(90f); postScale(-1f, 1f) }
        ExifInterface.ORIENTATION_TRANSVERSE -> giro.apply { postRotate(270f); postScale(-1f, 1f) }
        else -> return imagen
    }
    return Bitmap.createBitmap(imagen, 0, 0, imagen.width, imagen.height, giro, true)
}

/** Recorta [region] y la guarda en PNG de 512 × 512, como el `canvas` del sitio. */
fun recortarFoto(imagen: Bitmap, region: RegionFoto): ByteArray {
    val recorte = Bitmap.createBitmap(imagen, region.izquierda, region.arriba, region.lado, region.lado)
    val final = Bitmap.createScaledBitmap(recorte, LADO_FINAL_FOTO, LADO_FINAL_FOTO, true)
    return ByteArrayOutputStream().use { salida ->
        final.compress(Bitmap.CompressFormat.PNG, 100, salida)
        salida.toByteArray()
    }
}

/** «Encuadrá tu foto»: arrastrar con un dedo, zoom con dos o con el deslizador. */
@Composable
fun DialogoEncuadre(
    imagen: Bitmap,
    guardando: Boolean,
    error: String?,
    onGuardar: (RegionFoto) -> Unit,
    onCancelar: () -> Unit,
) {
    val ancho = imagen.width
    val alto = imagen.height
    val mapa = remember(imagen) { imagen.asImageBitmap() }
    var encuadre by remember(imagen) { mutableStateOf(Encuadre.inicial(ancho, alto)) }
    var lado by remember { mutableFloatStateOf(0f) }

    Dialog(
        onDismissRequest = { if (!guardando) onCancelar() },
        properties = DialogProperties(dismissOnClickOutside = false),
    ) {
        Column(
            Modifier
                .fillMaxWidth()
                .background(Color.White, RoundedCornerShape(24.dp))
                .padding(24.dp),
        ) {
            Text("Encuadrá tu foto", style = estiloDisplay(20, FontWeight.ExtraBold), color = EstuColores.Slate900)
            Text(
                "Arrastrá la imagen para centrarla y ajustá el zoom.",
                style = estilo(14),
                color = EstuColores.Slate500,
                modifier = Modifier.padding(top = 4.dp),
            )
            Box(
                Modifier
                    .padding(top = 20.dp)
                    .align(Alignment.CenterHorizontally)
                    .widthIn(max = 288.dp)
                    .fillMaxWidth()
                    .aspectRatio(1f)
                    .clip(RoundedCornerShape(16.dp))
                    .background(EstuColores.Slate100)
                    .onSizeChanged { lado = it.width.toFloat() }
                    .semantics { contentDescription = "Encuadre de la foto" }
                    .pointerInput(imagen) {
                        detectTransformGestures { _, arrastre, cambioZoom, _ ->
                            if (lado <= 0f || guardando) return@detectTransformGestures
                            val conZoom = limitarEncuadre(
                                encuadre.copy(zoom = encuadre.zoom * cambioZoom),
                                lado, ancho, alto,
                            )
                            encuadre = moverEncuadre(conZoom, arrastre.x, arrastre.y, lado, ancho, alto)
                        }
                    },
            ) {
                Canvas(Modifier.matchParentSize()) {
                    if (lado <= 0f) return@Canvas
                    val actual = limitarEncuadre(encuadre, lado, ancho, alto)
                    val escala = escalaEncuadre(lado, ancho, alto, actual.zoom)
                    val izquierda = lado / 2f - actual.centroX * escala
                    val arriba = lado / 2f - actual.centroY * escala
                    drawImage(
                        mapa,
                        srcOffset = IntOffset.Zero,
                        srcSize = IntSize(ancho, alto),
                        dstOffset = IntOffset(izquierda.roundToInt(), arriba.roundToInt()),
                        dstSize = IntSize((ancho * escala).roundToInt(), (alto * escala).roundToInt()),
                    )
                    // Fuera del círculo, oscurecido (`box-shadow` del sitio).
                    val velo = Path().apply {
                        fillType = PathFillType.EvenOdd
                        addRect(Rect(Offset.Zero, size))
                        addOval(Rect(Offset.Zero, Size(size.width, size.height)))
                    }
                    drawPath(velo, Color(0xFF0F172A).copy(alpha = 0.55f))
                    drawCircle(Color.White, radius = size.minDimension / 2f - 1.dp.toPx(), style = Stroke(2.dp.toPx()))
                }
            }
            Row(
                Modifier.padding(top = 20.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Icon(Icons.Outlined.ZoomOut, null, tint = EstuColores.Slate400, modifier = Modifier.size(16.dp))
                Slider(
                    value = encuadre.zoom,
                    onValueChange = { zoom ->
                        encuadre = if (lado > 0f) {
                            limitarEncuadre(encuadre.copy(zoom = zoom), lado, ancho, alto)
                        } else {
                            encuadre.copy(zoom = zoom)
                        }
                    },
                    valueRange = ZOOM_MINIMO..ZOOM_MAXIMO,
                    enabled = !guardando,
                    colors = SliderDefaults.colors(
                        thumbColor = EstuColores.Indigo600,
                        activeTrackColor = EstuColores.Indigo600,
                    ),
                    modifier = Modifier.weight(1f).semantics { contentDescription = "Zoom" },
                )
                Icon(Icons.Outlined.ZoomIn, null, tint = EstuColores.Slate400, modifier = Modifier.size(16.dp))
            }
            error?.let {
                Text(
                    it,
                    style = estilo(12, FontWeight.SemiBold),
                    color = EstuColores.Rose600,
                    modifier = Modifier.padding(top = 12.dp),
                )
            }
            Row(
                Modifier.fillMaxWidth().padding(top = 24.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.End),
            ) {
                BotonEncuadre(
                    texto = "Cancelar",
                    fondo = Color.White,
                    color = EstuColores.Slate700,
                    borde = true,
                    habilitado = !guardando,
                    onClick = onCancelar,
                )
                BotonEncuadre(
                    texto = if (guardando) "Guardando…" else "Guardar foto",
                    fondo = EstuColores.Brand600,
                    color = Color.White,
                    habilitado = !guardando && lado > 0f,
                    onClick = { onGuardar(regionEncuadre(encuadre, lado, ancho, alto)) },
                )
            }
        }
    }
}

@Composable
private fun BotonEncuadre(
    texto: String,
    fondo: Color,
    color: Color,
    habilitado: Boolean,
    borde: Boolean = false,
    onClick: () -> Unit,
) {
    Box(
        Modifier
            .alpha(if (habilitado) 1f else 0.6f)
            .clip(CircleShape)
            .background(fondo, CircleShape)
            .then(if (borde) Modifier.border(1.dp, EstuColores.Slate200, CircleShape) else Modifier)
            .clickable(enabled = habilitado, role = Role.Button, onClick = onClick)
            .padding(horizontal = 20.dp, vertical = 10.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(texto, style = estilo(14, FontWeight.SemiBold), color = color)
    }
}
