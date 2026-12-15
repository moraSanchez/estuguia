package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.ResumenPanel

/** Una tarjeta del resumen: los textos de `web/panel.html` y `web/panel_moderacion.html`. */
data class TarjetaResumen(
    val tipo: TipoTarjeta,
    val titulo: String,
    val cantidad: Int,
    val nota: String? = null,
)

/** Define el ícono y el color de cada tarjeta. */
enum class TipoTarjeta {
    Borradores, Publicadas, Incompletas, Alertas,
    Pendientes, Denunciadas, Respuestas, Ocultas,
}

/** Las cuatro tarjetas de la revisión del catálogo, en el orden de la web. */
fun tarjetasCatalogo(resumen: ResumenPanel): List<TarjetaResumen> = listOf(
    TarjetaResumen(
        TipoTarjeta.Borradores, "Borradores por revisar",
        resumen.catalogo.borradores, "detectados por la ingesta",
    ),
    TarjetaResumen(
        TipoTarjeta.Publicadas, "Carreras publicadas",
        resumen.catalogo.publicadas, "visibles en el sitio y la app",
    ),
    TarjetaResumen(
        TipoTarjeta.Incompletas, "Faltan datos",
        resumen.catalogo.incompletas, "sin área, título o duración",
    ),
    TarjetaResumen(
        TipoTarjeta.Alertas, "Alertas de cambio",
        resumen.alertas.abiertas, "${resumen.alertas.altas} de prioridad alta",
    ),
)

/** Las cuatro tarjetas de la moderación, en el orden de la web. */
fun tarjetasModeracion(resumen: ResumenPanel): List<TarjetaResumen> = listOf(
    TarjetaResumen(TipoTarjeta.Pendientes, "Publicaciones en moderación", resumen.moderacion.pendientes),
    TarjetaResumen(TipoTarjeta.Denunciadas, "Con denuncias sin revisar", resumen.moderacion.denunciadas),
    TarjetaResumen(TipoTarjeta.Respuestas, "Respuestas en moderación", resumen.moderacion.respuestas),
    TarjetaResumen(TipoTarjeta.Ocultas, "Ocultas", resumen.moderacion.ocultas),
)

/** «3 borradores con datos completos, listos para publicar.», o null si no hay. */
fun textoListasParaPublicar(cantidad: Int): String? = when {
    cantidad <= 0 -> null
    cantidad == 1 -> "1 borrador con datos completos, listo para publicar."
    else -> "$cantidad borradores con datos completos, listos para publicar."
}
