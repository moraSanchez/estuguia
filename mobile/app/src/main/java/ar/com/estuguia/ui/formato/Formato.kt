package ar.com.estuguia.ui.formato

import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeParseException

/*
 * Formatos de texto iguales a los filtros de las plantillas de Django
 * (`floatformat`, `date`, `pluralize`) y a los parciales de la web.
 */

/** Zona horaria del backend (`TIME_ZONE`), para mostrar las fechas igual. */
val ZONA_ARGENTINA: ZoneId = ZoneId.of("America/Argentina/Buenos_Aires")

private val MESES = listOf(
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)

/** `floatformat:"-1"` en español: `"2.5"` → `"2,5"`, `"3.0"` → `"3"`. */
fun numeroDecimal(decimal: String?): String {
    if (decimal.isNullOrBlank()) return ""
    val valor = decimal.toBigDecimalOrNull()?.stripTrailingZeros()?.toPlainString() ?: return decimal
    return valor.replace('.', ',')
}

/** `"2.5"` → `"2,5 años"`, `"3.0"` → `"3 años"`, `"1"` → `"1 año"`. */
fun formatearDuracion(decimal: String?): String {
    val numero = numeroDecimal(decimal)
    if (numero.isEmpty()) return ""
    return "$numero ${if (numero == "1") "año" else "años"}"
}

/** `get_modalidad_display` de `OfertaSede.Modalidad`. */
fun nombreModalidad(valor: String): String = when (valor) {
    "presencial" -> "Presencial"
    "semipresencial" -> "Semipresencial"
    "a_distancia" -> "A distancia"
    else -> valor
}

/** Como la web: localidades separadas por " · " o "A confirmar". */
fun textoUbicacion(localidades: List<String>): String =
    localidades.joinToString(" · ").ifEmpty { "A confirmar" }

/** Como la web: modalidades separadas por coma o "A confirmar". */
fun textoModalidad(modalidades: List<String>): String =
    modalidades.joinToString(", ") { nombreModalidad(it) }.ifEmpty { "A confirmar" }

/** `pluralize`: agrega la `s` si la cantidad no es 1. */
fun plural(cantidad: Int, palabra: String): String = if (cantidad == 1) palabra else "${palabra}s"

/**
 * Iniciales del logo del instituto (`parciales/iniciales.html`): la
 * primera letra del nombre y la de la segunda y tercera palabra.
 */
fun inicialesInstituto(nombre: String): String {
    val palabras = nombre.split(Regex("\\s+")).filter { it.isNotEmpty() }
    val primera = nombre.trim().take(1).uppercase()
    return primera + palabras.drop(1).take(2).joinToString("") { it.take(1).uppercase() }
}

/**
 * Iniciales de las sugerencias del buscador del inicio (`inicio.js`):
 * palabras de más de 2 letras, hasta 3, o las 2 primeras letras.
 */
fun inicialesSugerencia(nombre: String): String =
    nombre.split(Regex("\\s+"))
        .filter { it.length > 2 }
        .take(3)
        .joinToString("") { it.take(1).uppercase() }
        .ifEmpty { nombre.take(2).uppercase() }

/** Fecha de la API (`AAAA-MM-DD` o fecha y hora ISO) en la zona del backend. */
fun fechaLocal(iso: String?): LocalDate? {
    if (iso.isNullOrBlank()) return null
    return try {
        if (iso.length <= 10) {
            LocalDate.parse(iso)
        } else {
            OffsetDateTime.parse(iso).atZoneSameInstant(ZONA_ARGENTINA).toLocalDate()
        }
    } catch (_: DateTimeParseException) {
        null
    }
}

/** `date:"j/n/Y"`: `2027-03-05` → `5/3/2027`. */
fun fechaCorta(iso: String?): String =
    fechaLocal(iso)?.let { "${it.dayOfMonth}/${it.monthValue}/${it.year}" }.orEmpty()

/** `date:"d/m/Y"`: `2027-03-05` → `05/03/2027`. */
fun fechaDosDigitos(iso: String?): String = fechaLocal(iso)?.let {
    "${it.dayOfMonth.toString().padStart(2, '0')}/${it.monthValue.toString().padStart(2, '0')}/${it.year}"
}.orEmpty()

/** `date:"j \d\e F"`: `3 de marzo`. */
fun diaYMes(fecha: LocalDate): String = "${fecha.dayOfMonth} de ${MESES[fecha.monthValue - 1]}"

/** Período de inscripción: `del 3 de marzo al 15 de abril de 2027`. */
fun rangoInscripcion(inicio: String, fin: String): String {
    val desde = fechaLocal(inicio) ?: return ""
    val hasta = fechaLocal(fin) ?: return ""
    return "del ${diaYMes(desde)} al ${diaYMes(hasta)} de ${hasta.year}"
}

/** Etiqueta de un período, como `ficha_carrera.html`. */
enum class EstadoPeriodo { Abierta, Proximamente, Cerrada }

fun estadoPeriodo(inicio: String, fin: String, hoy: LocalDate = LocalDate.now(ZONA_ARGENTINA)): EstadoPeriodo {
    val desde = fechaLocal(inicio) ?: return EstadoPeriodo.Cerrada
    val hasta = fechaLocal(fin) ?: return EstadoPeriodo.Cerrada
    return when {
        !hoy.isBefore(desde) && !hoy.isAfter(hasta) -> EstadoPeriodo.Abierta
        hoy.isBefore(desde) -> EstadoPeriodo.Proximamente
        else -> EstadoPeriodo.Cerrada
    }
}

/** Fecha y hora de la API en la zona del backend, o `null`. */
fun fechaHoraLocal(iso: String?): LocalDateTime? {
    if (iso.isNullOrBlank() || iso.length <= 10) return null
    return try {
        OffsetDateTime.parse(iso).atZoneSameInstant(ZONA_ARGENTINA).toLocalDateTime()
    } catch (_: DateTimeParseException) {
        null
    }
}

/** `date:"j/n/Y H:i"`: `5/3/2027 09:05`. */
fun fechaHora(iso: String?): String = fechaHoraLocal(iso)?.let {
    "${it.dayOfMonth}/${it.monthValue}/${it.year} ${it.hour.toString().padStart(2, '0')}:${it.minute.toString().padStart(2, '0')}"
}.orEmpty()

/** `date:"d/m/Y H:i"`: `05/03/2027 09:05`. */
fun fechaHoraDosDigitos(iso: String?): String = fechaHoraLocal(iso)?.let {
    val dosDigitos = { n: Int -> n.toString().padStart(2, '0') }
    "${dosDigitos(it.dayOfMonth)}/${dosDigitos(it.monthValue)}/${it.year} ${dosDigitos(it.hour)}:${dosDigitos(it.minute)}"
}.orEmpty()

/** `date:"j/n"`: `5/3`. */
fun diaMesCorto(iso: String?): String =
    fechaLocal(iso)?.let { "${it.dayOfMonth}/${it.monthValue}" }.orEmpty()

/**
 * `timesince` de Django en castellano, con dos unidades contiguas como
 * máximo: «3 días, 2 horas», «1 semana», «0 minutos».
 */
fun tiempoDesde(iso: String?, ahora: Instant = Instant.now()): String {
    if (iso.isNullOrBlank()) return ""
    val desde = try {
        OffsetDateTime.parse(iso).toInstant()
    } catch (_: DateTimeParseException) {
        return ""
    }
    var segundos = (ahora.epochSecond - desde.epochSecond).coerceAtLeast(0)
    val unidades = listOf(
        Triple(60L * 60 * 24 * 365, "año", "años"),
        Triple(60L * 60 * 24 * 30, "mes", "meses"),
        Triple(60L * 60 * 24 * 7, "semana", "semanas"),
        Triple(60L * 60 * 24, "día", "días"),
        Triple(60L * 60, "hora", "horas"),
        Triple(60L, "minuto", "minutos"),
    )
    val cantidades = unidades.map { (largo, _, _) ->
        (segundos / largo).also { segundos -= it * largo }
    }
    val primera = cantidades.indexOfFirst { it > 0 }
    if (primera < 0) return "0 minutos"
    fun texto(indice: Int): String {
        val (_, singular, plural) = unidades[indice]
        val n = cantidades[indice]
        return "$n ${if (n == 1L) singular else plural}"
    }
    val segunda = primera + 1
    return if (segunda < unidades.size && cantidades[segunda] > 0) "${texto(primera)}, ${texto(segunda)}" else texto(primera)
}
