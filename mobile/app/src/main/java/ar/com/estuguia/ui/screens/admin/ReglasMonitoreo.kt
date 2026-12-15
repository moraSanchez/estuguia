package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.AlertaCambio
import ar.com.estuguia.data.model.CorridaMonitoreo
import ar.com.estuguia.data.model.FuenteMonitoreo
import ar.com.estuguia.data.model.Monitoreo
import ar.com.estuguia.ui.formato.fechaHoraDosDigitos
import ar.com.estuguia.ui.formato.fechaHoraLocal
import java.time.format.DateTimeFormatter

// Textos y reglas de `web/panel_monitoreo.html`.

const val FILTRO_ALERTAS_INICIAL = "abiertas"

/** El `maxlength` del motivo en la web. */
const val LARGO_MOTIVO = 1000

/** El mismo texto que responde el servidor si falta. */
const val MOTIVO_OBLIGATORIO = "Indicá el motivo para descartar la alerta."

/** Posición del título «Alertas de cambio» en la lista de la pantalla. */
const val INDICE_ALERTAS = 2

/** Como el `truncatechars` de la web. */
const val LARGO_ERROR_FUENTE = 200

private val DIA_Y_HORA: DateTimeFormatter = DateTimeFormatter.ofPattern("dd/MM HH:mm")

enum class AccionAlerta(val clave: String) {
    Revisar("revisar"),
    Descartar("descartar"),
}

/** Lo que se está enviando, para marcar el botón que se tocó. */
sealed interface PedidoMonitoreo

data class PedidoAlerta(val id: Int, val accion: AccionAlerta) : PedidoMonitoreo

/** «Chequear ahora» de una fuente. */
data class PedidoChequeo(val id: Int) : PedidoMonitoreo

data object PedidoImportar : PedidoMonitoreo

/** El formulario «Descartar» abierto en una alerta. */
data class Descarte(val motivo: String = "", val error: String? = null)

/** Posición del título «Fuentes vigiladas»: después de las alertas y su paginación. */
fun indiceFuentes(datos: Monitoreo): Int {
    val filas = maxOf(datos.alertas.size, 1)
    val paginacion = if (datos.paginas > 1) 1 else 0
    return INDICE_ALERTAS + 1 + filas + paginacion
}

/** El filtro de fuentes que abre cada tarjeta, o null si no es de fuentes. */
fun estadoFuentesDe(tipo: TipoTarjeta): String? = when (tipo) {
    TipoTarjeta.Fuentes -> "activo"
    TipoTarjeta.FuentesConError -> "con_error"
    else -> null
}

/** Las cuatro tarjetas del monitoreo, en el orden de la web. */
fun tarjetasMonitoreo(datos: Monitoreo): List<TarjetaResumen> = listOf(
    TarjetaResumen(
        TipoTarjeta.Alertas, "Alertas por revisar",
        datos.resumen.abiertas, "${datos.resumen.altas} de prioridad alta",
    ),
    TarjetaResumen(
        TipoTarjeta.Fuentes, "Fuentes vigiladas",
        datos.fuentes.activas, "de ${datos.fuentes.total} cargadas",
    ),
    TarjetaResumen(
        TipoTarjeta.FuentesConError, "Fuentes con error",
        datos.fuentes.conError, "caídas varias veces seguidas",
    ),
    tarjetaCorrida(datos.corrida),
)

private fun tarjetaCorrida(corrida: CorridaMonitoreo?): TarjetaResumen {
    val titulo = "Última corrida"
    if (corrida == null) {
        return TarjetaResumen(
            TipoTarjeta.Corrida, titulo, valor = "Nunca", nota = "Todavía no se chequeó ninguna fuente",
        )
    }
    val origen = if (corrida.origen == "panel") "Desde el panel" else "Revisión automática"
    return TarjetaResumen(
        TipoTarjeta.Corrida,
        titulo,
        valor = fechaHoraLocal(corrida.iniciadaEn)?.format(DIA_Y_HORA).orEmpty(),
        nota = listOfNotNull(origen, corrida.lanzadaPor).joinToString(" · "),
        detalle = listOf(
            contar(corrida.fuentesRevisadas, "revisada", "revisadas"),
            contar(corrida.cambios, "cambio", "cambios"),
            contar(corrida.errores, "error", "errores"),
        ).joinToString(" · "),
    )
}

private fun contar(cantidad: Int, uno: String, varios: String) = "$cantidad ${if (cantidad == 1) uno else varios}"

fun textoPrioridad(alerta: AlertaCambio): String = "Prioridad ${alerta.prioridadNombre.lowercase()}"

fun textoAlertasAbiertas(cantidad: Int): String =
    "$cantidad ${if (cantidad == 1) "alerta abierta" else "alertas abiertas"}"

/** «Último chequeo: nunca · Último cambio: —». */
fun textoChequeos(fuente: FuenteMonitoreo): String {
    val chequeo = fechaHoraDosDigitos(fuente.ultimoChequeo).ifEmpty { "nunca" }
    val cambio = fechaHoraDosDigitos(fuente.ultimoCambio).ifEmpty { "—" }
    return "Último chequeo: $chequeo · Último cambio: $cambio"
}

/** «2 fallos seguidos», o null si la última vez anduvo. */
fun textoFallos(fuente: FuenteMonitoreo): String? =
    fuente.fallosConsecutivos.takeIf { it > 0 }?.let { contar(it, "fallo seguido", "fallos seguidos") }
