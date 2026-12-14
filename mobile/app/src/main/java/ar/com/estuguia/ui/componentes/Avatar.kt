package ar.com.estuguia.ui.componentes

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * `parciales/avatar.html`: la foto de perfil (recortada en círculo, con
 * anillo blanco) o, si no hay, las iniciales sobre el degradé.
 */
@Composable
fun AvatarUsuario(
    foto: Bitmap?,
    iniciales: String,
    modifier: Modifier = Modifier,
    tamanio: Dp = 32.dp,
    tamanioTexto: TextUnit = 12.sp,
    anillo: Dp = 2.dp,
) {
    if (foto == null) {
        AvatarIniciales(iniciales, modifier, tamanio, tamanioTexto, anillo)
        return
    }
    val imagen = remember(foto) { foto.asImageBitmap() }
    Image(
        bitmap = imagen,
        contentDescription = null,
        contentScale = ContentScale.Crop,
        modifier = modifier
            .size(tamanio)
            .shadow(1.dp, CircleShape)
            .background(Color.White, CircleShape)
            .padding(anillo)
            .clip(CircleShape),
    )
}
