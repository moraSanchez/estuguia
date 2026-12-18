package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.DenunciaPendiente
import ar.com.estuguia.data.model.Moderacion
import ar.com.estuguia.data.model.PublicacionModeracion
import ar.com.estuguia.data.model.RespuestaModeracion
import ar.com.estuguia.ui.formato.fechaHoraDosDigitos
import ar.com.estuguia.ui.formato.plural

// Textos y reglas de `web/panel_moderacion.html`.

const val FILTRO_MODERACION_INICIAL = "pendientes"

const val LARGO_TEXTO_PUBLICACION = 600
const val LARGO_TEXTO_RESPUESTA = 500
const val LARGO_TITULO_RESPUESTA = 60
const val LARGO_INSTITUTO = 40

/** Qué se modera: define la ruta de la API. */
enum class ObjetoModeracion { Publicacion, Respuesta }

/** Estilo del botón: degradé, blanco con borde, ámbar o rosa. */
enum class VarianteAccion { Ok, Neutro, Aviso, Peligro }

enum class AccionModeracion(val clave: String, val etiqueta: String, val variante: VarianteAccion) {
    Publicar("publicar", "Publicar", VarianteAccion.Ok),
    Rechazar("rechazar", "Rechazar", VarianteAccion.Neutro),
    Ocultar("ocultar", "Ocultar", VarianteAccion.Neutro),
    Desestimar("desestimar", "Desestimar denuncias", VarianteAccion.Neutro),
    Eliminar("eliminar", "Eliminar", VarianteAccion.Peligro),

    /**
     * Respuesta publicada con denuncias: la web la llama «Desestimar
     * denuncias», pero envía `publicar`. Va después de [Publicar] para que
     * `accionesDe(publicacion)` siga eligiendo «Publicar» con esa clave.
     */
    DesestimarRespuesta("publicar", "Desestimar denuncias", VarianteAccion.Neutro),
}

/** Una acción sobre un elemento concreto, para confirmarla o ejecutarla. */
data class PedidoModeracion(val objeto: ObjetoModeracion, val id: Int, val accion: AccionModeracion)

/** Los botones que manda el servidor; una acción que la app no conoce se ignora. */
fun accionesDe(publicacion: PublicacionModeracion): List<AccionModeracion> =
    publicacion.acciones.mapNotNull { clave -> AccionModeracion.entries.find { it.clave == clave } }

/**
 * Las respuestas por revisar (denunciadas) tienen tres botones; el primero
 * depende del estado, como `panel_moderacion.html`. Los dos envían `publicar`.
 */
fun accionesDe(respuesta: RespuestaModeracion): List<AccionModeracion> = listOf(
    if (respuesta.publicada) AccionModeracion.DesestimarRespuesta else AccionModeracion.Publicar,
    AccionModeracion.Rechazar,
    AccionModeracion.Eliminar,
)

/** Solo «Eliminar» pide confirmación (`data-confirmar`); el resto es inmediato. */
fun textoConfirmacion(pedido: PedidoModeracion): String? = when {
    pedido.accion != AccionModeracion.Eliminar -> null
    pedido.objeto == ObjetoModeracion.Publicacion ->
        "¿Eliminar esta publicación con sus respuestas y denuncias? No se puede deshacer."
    else -> "¿Eliminar esta respuesta? No se puede deshacer."
}

/** `truncatechars`: el largo total incluye los puntos suspensivos. */
fun recortar(texto: String, largo: Int): String {
    if (texto.codePointCount(0, texto.length) <= largo) return texto
    return texto.substring(0, texto.offsetByCodePoints(0, largo - 1)) + "…"
}

/** «Consulta · Cursada» o «Reseña». */
fun textoTipo(publicacion: PublicacionModeracion): String =
    listOf(publicacion.tipoNombre, publicacion.categoriaNombre).filter { it.isNotEmpty() }.joinToString(" · ")

/** «Instituto · 4/5», o null en las consultas. */
fun textoInstituto(publicacion: PublicacionModeracion): String? = publicacion.instituto?.let { nombre ->
    recortar(nombre, LARGO_INSTITUTO) + publicacion.puntaje?.let { " · $it/5" }.orEmpty()
}

fun textoDenuncias(cantidad: Int): String = "$cantidad ${plural(cantidad, "denuncia")}"

/** «Lucía M. (correo) · Aspirante · 05/03/2027 09:05 · moderada por Agustina». */
fun pieDe(publicacion: PublicacionModeracion): String =
    pie(publicacion.autor, publicacion.autorEmail, publicacion.relacionNombre, publicacion.creadaEn) +
        publicacion.moderadaPor?.let { " · moderada por $it" }.orEmpty()

/** El de la publicación más el estado: «… · 05/03/2027 09:05 · Publicada». */
fun pieDe(respuesta: RespuestaModeracion): String =
    pie(respuesta.autor, respuesta.autorEmail, respuesta.relacionNombre, respuesta.creadaEn) +
        respuesta.estadoNombre.takeIf { it.isNotEmpty() }?.let { " · $it" }.orEmpty()

private fun pie(autor: String, email: String, relacion: String, creadaEn: String) =
    "$autor ($email) · $relacion · ${fechaHoraDosDigitos(creadaEn)}"

fun motivoDe(denuncia: DenunciaPendiente): String = denuncia.motivo.ifEmpty { "Sin motivo" }

/** `date:"d/m H:i"`: `05/03 09:05`. */
fun fechaDenuncia(denuncia: DenunciaPendiente): String {
    val completa = fechaHoraDosDigitos(denuncia.creadaEn) // dd/mm/aaaa hh:mm
    return if (completa.isEmpty()) "" else completa.take(5) + completa.drop(10)
}

/**
 * Elementos fijos de la lista antes de «Publicaciones»: el encabezado y
 * las tarjetas.
 */
const val INDICE_PUBLICACIONES = 2

/** Posición de «Respuestas por revisar» en la lista (el ancla `#respuestas`). */
fun indiceRespuestas(datos: Moderacion): Int {
    val filas = maxOf(1, datos.publicaciones.size) // vacía, muestra un aviso
    val paginacion = if (datos.paginas > 1) 1 else 0
    return INDICE_PUBLICACIONES + 1 + filas + paginacion
}
