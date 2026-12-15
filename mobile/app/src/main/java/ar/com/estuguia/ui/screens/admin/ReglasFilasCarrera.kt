package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.api.ErroresFilas
import ar.com.estuguia.data.model.OfertaEditor
import ar.com.estuguia.data.model.OpcionId
import ar.com.estuguia.data.model.PeriodoEditor
import ar.com.estuguia.ui.formato.fechaDosDigitos
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject

// «Dónde se dicta» e «Inscripción» del editor: las filas de los formsets de
// la web (`parciales/fila_oferta.html` y `fila_periodo.html`).

const val SIN_SEDE = "Elegí la sede"
const val SIN_MODALIDAD = "Elegí la modalidad"
const val SIN_SEDES = "Este instituto todavía no tiene sedes cargadas."

/** Una fila: [clave] es su id, o un número negativo si todavía no se guardó. */
sealed interface Fila {
    val clave: Int

    /** Se borra al guardar. */
    val quitar: Boolean

    /** Los datos, con los nombres de la API. */
    fun datos(): Map<String, JsonPrimitive>

    /** Sin nada cargado: como en la web, no se guarda. */
    val vacia: Boolean
}

val Fila.esNueva: Boolean get() = clave < 0

data class FilaOferta(
    override val clave: Int,
    val sede: Int? = null,
    val modalidad: String = "",
    val turnos: String = "",
    override val quitar: Boolean = false,
) : Fila {
    override fun datos() = mapOf(
        "sede" to (sede?.let { JsonPrimitive(it) } ?: JsonNull),
        "modalidad" to JsonPrimitive(modalidad),
        "turnos" to JsonPrimitive(turnos),
    )

    override val vacia get() = sede == null && modalidad.isEmpty() && turnos.isBlank()

    companion object {
        fun de(oferta: OfertaEditor) = FilaOferta(oferta.id, oferta.sede, oferta.modalidad, oferta.turnos)
    }
}

data class FilaPeriodo(
    override val clave: Int,
    val ciclo: String = "",
    /** `AAAA-MM-DD`, igual que [fin]. */
    val inicio: String = "",
    val fin: String = "",
    override val quitar: Boolean = false,
) : Fila {
    override fun datos() = mapOf(
        "ciclo_lectivo" to JsonPrimitive(ciclo.trim()),
        "fecha_inicio" to JsonPrimitive(inicio),
        "fecha_fin" to JsonPrimitive(fin),
    )

    override val vacia get() = ciclo.isBlank() && inicio.isEmpty() && fin.isEmpty()

    companion object {
        fun de(periodo: PeriodoEditor) =
            FilaPeriodo(periodo.id, periodo.cicloLectivo.toString(), periodo.fechaInicio, periodo.fechaFin)
    }
}

/**
 * Las filas que se mandan: nuevas, cambiadas o a quitar. Las demás no se
 * mandan, para no pisar lo que otra persona haya cambiado en la web.
 */
fun <T : Fila> filasCambiadas(filas: List<T>, originales: List<T>): List<T> = filas.filter { it !in originales }

fun cuerpoDeFilas(filas: List<Fila>): JsonArray = JsonArray(
    filas.map { fila ->
        buildJsonObject {
            if (!fila.esNueva) put("id", JsonPrimitive(fila.clave))
            if (fila.quitar) put("quitar", JsonPrimitive(true))
            fila.datos().forEach { (campo, valor) -> put(campo, valor) }
        }
    },
)

/** La clave de la próxima fila nueva. */
fun claveNueva(filas: List<Fila>): Int = minOf(0, filas.minOfOrNull { it.clave } ?: 0) - 1

/** Reemplaza la fila editada o agrega la nueva; una nueva sin datos se descarta. */
fun <T : Fila> conFila(filas: List<T>, fila: T): List<T> = when {
    fila.esNueva && fila.vacia -> filas.filter { it.clave != fila.clave }
    filas.any { it.clave == fila.clave } -> filas.map { if (it.clave == fila.clave) fila else it }
    else -> filas + fila
}

/** Errores de una lista: los generales y, por clave de fila, los de cada campo. */
data class ErroresLista(val general: String? = null, val filas: Map<Int, Map<String, String>> = emptyMap()) {
    val hay: Boolean get() = general != null || filas.isNotEmpty()

    /** Al cambiar la lista se borran el error general y los de los campos corregidos. */
    fun trasCambio(antes: List<Fila>, ahora: List<Fila>): ErroresLista {
        if (antes == ahora) return this
        val previas = antes.associateBy { it.clave }
        val quedan = ahora.mapNotNull { fila ->
            val errores = filas[fila.clave] ?: return@mapNotNull null
            val previa = previas[fila.clave]
            if (previa == fila) return@mapNotNull fila.clave to errores
            if (fila.quitar) return@mapNotNull null
            val viejos = previa?.datos().orEmpty()
            val datos = fila.datos()
            val siguen = errores.filterKeys { it in datos && datos[it] == viejos[it] }
            if (siguen.isEmpty()) null else fila.clave to siguen
        }.toMap()
        return ErroresLista(filas = quedan)
    }

    companion object {
        /** El 400 trae las filas en el orden en que se mandaron. */
        fun de(errores: ErroresFilas?, enviadas: List<Fila>) = ErroresLista(
            general = errores?.general,
            filas = errores?.filas.orEmpty().zip(enviadas)
                .filter { (errores, _) -> errores.isNotEmpty() }
                .associate { (errores, fila) -> fila.clave to errores },
        )
    }
}

/** Los errores que no son de un campo: van al pie de la fila. */
fun errorDeFila(errores: Map<String, String>, fila: Fila): String? =
    errores.filterKeys { it !in fila.datos() }.values.joinToString(" ").ifBlank { null }

private val ETIQUETAS = mapOf(
    "sede" to "Sede",
    "modalidad" to "Modalidad",
    "turnos" to "Turnos",
    "ciclo_lectivo" to "Ciclo lectivo",
    "fecha_inicio" to "Fecha inicio",
    "fecha_fin" to "Fecha fin",
    "direccion" to "Dirección",
    "localidad" to "Localidad",
    "lat" to "Latitud",
    "lng" to "Longitud",
    "cueanexo" to "CUE-anexo",
)

/** Los errores en la tarjeta de la fila, donde no se ven los campos: con su nombre. */
fun erroresConCampo(errores: Map<String, String>): String =
    errores.entries.joinToString("\n") { (campo, error) -> ETIQUETAS[campo]?.let { "$it: $error" } ?: error }

fun textoSede(fila: FilaOferta, sedes: List<OpcionId>): String =
    sedes.firstOrNull { it.id == fila.sede }?.etiqueta ?: "Sin sede"

fun textoPeriodo(fila: FilaPeriodo): String {
    fun fecha(valor: String) = if (valor.isEmpty()) "sin fecha" else fechaDosDigitos(valor)
    return "Del ${fecha(fila.inicio)} al ${fecha(fila.fin)}"
}
