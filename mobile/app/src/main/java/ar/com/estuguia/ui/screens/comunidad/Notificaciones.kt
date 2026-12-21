package ar.com.estuguia.ui.screens.comunidad

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import ar.com.estuguia.data.model.NotificacionComunidad
import ar.com.estuguia.ui.formato.tiempoDesde
import ar.com.estuguia.ui.screens.favoritos.estilo
import ar.com.estuguia.ui.theme.EstuColores

/** «Lucía M. respondió «¿Turno noche?»», como la lista del sitio. */
fun tituloNotificacion(notificacion: NotificacionComunidad): String =
    "${notificacion.actor} respondió «${notificacion.publicacionTitulo}»"

/**
 * La lista tras marcar leídas las de [publicacion] (al abrir una), o todas
 * si es null: lo mismo que hace el servidor, sin volver a pedirla.
 */
fun conLeidas(notificaciones: List<NotificacionComunidad>?, publicacion: Int? = null) =
    notificaciones?.map {
        if (publicacion == null || it.publicacionId == publicacion) it.copy(leida = true) else it
    }

/** El `Http404("Notificación no disponible.")` de la web. */
const val NOTIFICACION_NO_DISPONIBLE = "Notificación no disponible."

/** El mensaje de la web al marcar todas. */
const val TODAS_LEIDAS = "Marcaste todas como leídas."

/** Una notificación, como en «Mis consultas» › «Comunidad» del sitio. */
@Composable
fun FilaNotificacion(notificacion: NotificacionComunidad, onClick: () -> Unit) {
    val forma = RoundedCornerShape(16.dp)
    Row(
        Modifier
            .fillMaxWidth()
            .padding(vertical = 2.dp)
            .clip(forma)
            .background(if (notificacion.leida) Color.White else EstuColores.Brand50, forma)
            .clickable(onClick = onClick)
            .semantics(mergeDescendants = true) {
                if (!notificacion.leida) stateDescription = "Sin leer"
            }
            .padding(12.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(
            Modifier.size(40.dp).background(EstuColores.Indigo50, RoundedCornerShape(16.dp)),
            contentAlignment = Alignment.Center,
        ) {
            Icon(Icons.Outlined.ChatBubbleOutline, null, tint = EstuColores.Indigo600, modifier = Modifier.size(16.dp))
        }
        Column(Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.Top, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    tituloNotificacion(notificacion),
                    style = estilo(14, if (notificacion.leida) FontWeight.Normal else FontWeight.SemiBold),
                    color = EstuColores.Slate900,
                    modifier = Modifier.weight(1f),
                )
                Text("hace ${tiempoDesde(notificacion.creadaEn)}", style = estilo(11), color = EstuColores.Slate400)
            }
            Row(
                Modifier.padding(top = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    notificacion.extracto,
                    style = estilo(12),
                    color = EstuColores.Slate500,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                if (!notificacion.leida) Box(Modifier.size(10.dp).background(EstuColores.Rose500, CircleShape))
            }
        }
    }
}
