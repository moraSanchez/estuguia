package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.CarreraRevision

// Textos y reglas de `web/panel.html` y `panel.js`.

const val ORDEN_CATALOGO_INICIAL = "recientes"
const val LARGO_FUENTE = 32

/** Los parámetros de `/panel/`. */
data class FiltrosCatalogo(
    /** `""` (todas), `borrador` o `publicada`. */
    val estado: String = "",
    val texto: String = "",
    val incompletas: Boolean = false,
    val orden: String = ORDEN_CATALOGO_INICIAL,
    val pagina: Int = 1,
)

/** Adónde lleva cada tarjeta del catálogo, o null si todavía no está en la app. */
fun filtrosDe(tipo: TipoTarjeta): FiltrosCatalogo? = when (tipo) {
    TipoTarjeta.Borradores -> FiltrosCatalogo(estado = "borrador")
    TipoTarjeta.Publicadas -> FiltrosCatalogo(estado = "publicada")
    TipoTarjeta.Incompletas -> FiltrosCatalogo(estado = "borrador", incompletas = true)
    else -> null
}

/** El botón de cada fila. Solo las de [Publicar] se pueden seleccionar. */
enum class AccionCarrera(val clave: String, val etiqueta: String) {
    Publicar("publicar", "Publicar"),
    Completar("completar", "Completar datos"),
    Revisar("revisar", "Revisar"),
}

/** La decide el servidor; una que la app no conoce abre el editor. */
fun accionDe(carrera: CarreraRevision): AccionCarrera =
    AccionCarrera.entries.find { it.clave == carrera.accion } ?: AccionCarrera.Revisar

/** Ids de la página que tienen casilla. */
fun seleccionables(carreras: List<CarreraRevision>): Set<Int> =
    carreras.filter { accionDe(it) == AccionCarrera.Publicar }.map { it.id }.toSet()

fun textoSeleccion(cantidad: Int): String =
    "$cantidad ${if (cantidad == 1) "seleccionada" else "seleccionadas"}"

fun fuenteEsEnlace(fuente: String): Boolean = fuente.startsWith("http")

/** Sin `https://` y recortada, como en la tabla de la web. */
fun textoFuente(fuente: String): String {
    val visible = if (fuenteEsEnlace(fuente)) fuente.replace("https://", "").replace("http://", "") else fuente
    return recortar(visible, LARGO_FUENTE)
}

fun textoEstado(carrera: CarreraRevision): String =
    if (carrera.estado == "publicada") "Publicada" else "Borrador"

/** «Falta área, título» o «Completa». */
fun textoDatos(carrera: CarreraRevision): String =
    if (carrera.faltan.isEmpty()) "Completa" else "Falta ${carrera.faltan.joinToString(", ")}"
