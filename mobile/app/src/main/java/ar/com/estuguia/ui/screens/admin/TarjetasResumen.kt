package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.ResumenAlertas
import ar.com.estuguia.data.model.ResumenCatalogo
import ar.com.estuguia.data.model.ResumenModeracion

/** Una tarjeta del resumen: los textos de `web/panel.html` y `web/panel_moderacion.html`. */
data class TarjetaResumen(
    val tipo: TipoTarjeta,
    val titulo: String,
    val cantidad: Int = 0,
    val nota: String? = null,
    /** Texto en lugar de la cantidad (la fecha de «Última corrida»). */
    val valor: String? = null,
    /** Segunda línea, debajo de la nota. */
    val detalle: String? = null,
)

/** Define el ícono y el color de cada tarjeta. */
enum class TipoTarjeta {
    Borradores, Publicadas, Incompletas, Alertas,
    Pendientes, Denunciadas, Respuestas, Ocultas,
    Fuentes, FuentesConError, Corrida,
}

/** Las cuatro tarjetas de la revisión del catálogo, en el orden de la web. */
fun tarjetasCatalogo(resumen: ResumenCatalogo, alertas: ResumenAlertas): List<TarjetaResumen> = listOf(
    TarjetaResumen(
        TipoTarjeta.Borradores, "Borradores por revisar",
        resumen.borradores, "detectados por la ingesta",
    ),
    TarjetaResumen(
        TipoTarjeta.Publicadas, "Carreras publicadas",
        resumen.publicadas, "visibles en el sitio y la app",
    ),
    TarjetaResumen(
        TipoTarjeta.Incompletas, "Faltan datos",
        resumen.incompletas, "sin área, título o duración",
    ),
    TarjetaResumen(
        TipoTarjeta.Alertas, "Alertas de cambio",
        alertas.abiertas, "${alertas.altas} de prioridad alta",
    ),
)

/** Las cuatro tarjetas de la moderación, en el orden de la web. */
fun tarjetasModeracion(resumen: ResumenModeracion): List<TarjetaResumen> = listOf(
    TarjetaResumen(TipoTarjeta.Pendientes, "Publicaciones en moderación", resumen.pendientes),
    TarjetaResumen(TipoTarjeta.Denunciadas, "Con denuncias sin revisar", resumen.denunciadas),
    TarjetaResumen(TipoTarjeta.Respuestas, "Respuestas en moderación", resumen.respuestas),
    TarjetaResumen(TipoTarjeta.Ocultas, "Ocultas", resumen.ocultas),
)

/** El filtro de Moderación que abre cada tarjeta, o null si no es un filtro. */
fun filtroDe(tipo: TipoTarjeta): String? = when (tipo) {
    TipoTarjeta.Pendientes -> "pendientes"
    TipoTarjeta.Denunciadas -> "denunciadas"
    TipoTarjeta.Ocultas -> "ocultas"
    else -> null
}

/** «3 borradores con datos completos, listos para publicar.», o null si no hay. */
fun textoListasParaPublicar(cantidad: Int): String? = when {
    cantidad <= 0 -> null
    cantidad == 1 -> "1 borrador con datos completos, listo para publicar."
    else -> "$cantidad borradores con datos completos, listos para publicar."
}
