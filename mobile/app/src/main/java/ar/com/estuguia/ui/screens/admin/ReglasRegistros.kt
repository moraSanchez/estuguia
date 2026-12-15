package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.ConvenioEditor
import ar.com.estuguia.data.model.ConvenioPanel
import ar.com.estuguia.data.model.InstitutoEditor
import ar.com.estuguia.data.model.SedeInstituto
import ar.com.estuguia.ui.formato.ZONA_ARGENTINA
import ar.com.estuguia.ui.formato.fechaDosDigitos
import ar.com.estuguia.ui.formato.fechaLocal
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import java.time.LocalDate

// Institutos y convenios (`InstitutoAdmin` y `ConvenioAdmin` del Django
// Admin). La validación la hace el servidor, con las reglas del admin.

const val SIN_LOCALIDAD = "Elegí la localidad"
const val REDES_MAL_ESCRITAS = "Escribí una por línea, así: instagram: https://…"

/** Los nombres de los campos en la API. */
object Campo {
    const val NOMBRE = "nombre"
    const val CUE = "cue"
    const val GESTION = "gestion"
    const val SITIO_WEB = "sitio_web"
    const val EMAIL = "email_contacto"
    const val TELEFONO = "telefono"
    const val REDES = "redes_sociales"
    const val CONVENIO_ACTIVO = "convenio_activo"
    const val VERIFICADO = "verificado_en"
    const val FUENTE = "fuente"
    const val FUENTE_TIPO = "nueva_fuente_tipo"
    const val FUENTE_URL = "nueva_fuente_url"
    const val FUENTE_FECHA = "nueva_fuente_fecha"

    const val INSTITUTO = "instituto"
    const val TIPO = "tipo"
    const val FECHA_INICIO = "fecha_inicio"
    const val ESTADO = "estado"
    const val PLAN = "plan"
    const val ESTADO_SUSCRIPCION = "estado_suscripcion"
    const val SUSCRIPCION_INICIO = "suscripcion_inicio"
    const val SUSCRIPCION_VENCE = "suscripcion_vence"
    const val CANCELAR = "cancelar_al_vencer"
}

val CAMPOS_FUENTE_NUEVA_REGISTRO = setOf(Campo.FUENTE_TIPO, Campo.FUENTE_URL, Campo.FUENTE_FECHA)
private val CAMPOS_FUENTE = CAMPOS_FUENTE_NUEVA_REGISTRO + Campo.FUENTE
private val CAMPOS_SI_NO = setOf(Campo.CONVENIO_ACTIVO, Campo.CANCELAR)
private val CAMPOS_ID = setOf(Campo.FUENTE, Campo.INSTITUTO)

/**
 * Lo que se está editando: cada campo como texto, con su nombre en la API y
 * en orden de aparición, y las sedes si es un instituto.
 */
data class FormularioRegistro(
    val valores: Map<String, String> = emptyMap(),
    val sedes: List<FilaSede> = emptyList(),
) {
    operator fun get(campo: String): String = valores[campo].orEmpty()

    fun con(campo: String, valor: String) = copy(valores = valores + (campo to valor))

    /**
     * El cuerpo del pedido: solo lo distinto de [original], para no pisar lo
     * que otra persona cambie en la web. La fuente va siempre.
     */
    fun aCambios(original: FormularioRegistro): JsonObject = buildJsonObject {
        valores.forEach { (campo, valor) ->
            if (campo in CAMPOS_FUENTE || valor != original[campo]) put(campo, aJson(campo, valor))
        }
        filasCambiadas(sedes, original.sedes).let { if (it.isNotEmpty()) put("sedes", cuerpoDeFilas(it)) }
    }

    private fun aJson(campo: String, valor: String): JsonElement = when (campo) {
        in CAMPOS_SI_NO -> JsonPrimitive(valor == SI)
        in CAMPOS_ID -> valor.toIntOrNull()?.let { JsonPrimitive(it) } ?: JsonNull
        Campo.REDES -> redesDesdeTexto(valor) ?: JsonObject(emptyMap())
        else -> JsonPrimitive(valor.trim())
    }

    companion object {
        const val SI = "true"
        const val NO = "false"

        fun siNo(valor: Boolean) = if (valor) SI else NO

        /** `null`: un instituto nuevo. La fecha de una fuente nueva arranca en hoy. */
        fun de(instituto: InstitutoEditor?, hoy: LocalDate = LocalDate.now(ZONA_ARGENTINA)) = FormularioRegistro(
            valores = linkedMapOf(
                Campo.NOMBRE to instituto?.nombre.orEmpty(),
                Campo.CUE to instituto?.cue.orEmpty(),
                Campo.GESTION to instituto?.gestion.orEmpty(),
                Campo.SITIO_WEB to instituto?.sitioWeb.orEmpty(),
                Campo.EMAIL to instituto?.emailContacto.orEmpty(),
                Campo.TELEFONO to instituto?.telefono.orEmpty(),
                Campo.REDES to textoRedes(instituto?.redesSociales),
                Campo.CONVENIO_ACTIVO to siNo(instituto?.convenioActivo == true),
                Campo.VERIFICADO to fechaLocal(instituto?.verificadoEn)?.toString().orEmpty(),
                Campo.FUENTE to "",
                Campo.FUENTE_TIPO to "",
                Campo.FUENTE_URL to "",
                Campo.FUENTE_FECHA to hoy.toString(),
            ),
            sedes = instituto?.sedes.orEmpty().map(FilaSede::de),
        )

        /** Lo mínimo para cargar una carrera; el resto va en su editor. */
        fun carreraNueva(hoy: LocalDate = LocalDate.now(ZONA_ARGENTINA)) = FormularioRegistro(
            linkedMapOf(
                Campo.INSTITUTO to "",
                Campo.NOMBRE to "",
                Campo.FUENTE to "",
                Campo.FUENTE_TIPO to "",
                Campo.FUENTE_URL to "",
                Campo.FUENTE_FECHA to hoy.toString(),
            ),
        )

        /** Un convenio nuevo arranca con los valores iniciales del admin. */
        fun de(convenio: ConvenioEditor?) = FormularioRegistro(
            linkedMapOf(
                Campo.INSTITUTO to convenio?.instituto?.toString().orEmpty(),
                Campo.TIPO to convenio?.tipo.orEmpty(),
                Campo.EMAIL to convenio?.emailContacto.orEmpty(),
                Campo.FECHA_INICIO to convenio?.fechaInicio.orEmpty(),
                Campo.ESTADO to (convenio?.estado ?: "vigente"),
                Campo.PLAN to (convenio?.plan ?: "basico"),
                Campo.ESTADO_SUSCRIPCION to (convenio?.estadoSuscripcion ?: "activa"),
                Campo.SUSCRIPCION_INICIO to convenio?.suscripcionInicio.orEmpty(),
                Campo.SUSCRIPCION_VENCE to convenio?.suscripcionVence.orEmpty(),
                Campo.CANCELAR to siNo(convenio?.cancelarAlVencer == true),
            ),
        )
    }
}

/** Una sede del instituto, editada en la hoja inferior. */
data class FilaSede(
    override val clave: Int,
    val direccion: String = "",
    val localidad: Int? = null,
    val lat: String = "",
    val lng: String = "",
    val cueanexo: String = "",
    /** Carreras que se dictan ahí; no se edita. */
    val carreras: Int = 0,
    override val quitar: Boolean = false,
) : Fila {
    override fun datos() = mapOf(
        "direccion" to JsonPrimitive(direccion.trim()),
        "localidad" to (localidad?.let { JsonPrimitive(it) } ?: JsonNull),
        "lat" to JsonPrimitive(lat.trim().replace(',', '.')),
        "lng" to JsonPrimitive(lng.trim().replace(',', '.')),
        "cueanexo" to JsonPrimitive(cueanexo.trim()),
    )

    override val vacia
        get() = direccion.isBlank() && localidad == null && lat.isBlank() && lng.isBlank() && cueanexo.isBlank()

    companion object {
        fun de(sede: SedeInstituto) = FilaSede(
            clave = sede.id,
            direccion = sede.direccion,
            localidad = sede.localidad,
            lat = sede.lat.orEmpty(),
            lng = sede.lng.orEmpty(),
            cueanexo = sede.cueanexo.orEmpty(),
            carreras = sede.cantidadCarreras,
        )
    }
}

fun detalleSede(fila: FilaSede, localidades: List<Pair<Int?, String>>): String {
    val localidad = fila.localidad?.let { id -> localidades.firstOrNull { it.first == id } }?.second ?: "Sin localidad"
    val carreras = "${fila.carreras} ${if (fila.carreras == 1) "carrera" else "carreras"}"
    return when {
        fila.carreras == 0 -> localidad
        fila.quitar -> "$localidad · $carreras ${if (fila.carreras == 1) "pierde" else "pierden"} esta sede"
        else -> "$localidad · $carreras"
    }
}

/** Una red por línea: `instagram: https://…`. */
fun textoRedes(redes: JsonObject?): String = redes.orEmpty().entries.joinToString("\n") { (red, valor) ->
    "$red: ${(valor as? JsonPrimitive)?.contentOrNull ?: valor.toString()}"
}

/** `null` si alguna línea está mal escrita. */
fun redesDesdeTexto(texto: String): JsonObject? {
    val pares = texto.lines().filter { it.isNotBlank() }.map { linea ->
        val red = linea.substringBefore(':', "").trim()
        val url = linea.substringAfter(':', "").trim()
        // «https://…» sin el nombre de la red también tiene dos puntos.
        if (red.isEmpty() || url.isEmpty() || url.startsWith("//")) return null
        red to JsonPrimitive(url)
    }
    return JsonObject(pares.toMap())
}

/** Lo único que se revisa antes de mandar: el resto lo valida el servidor. */
fun erroresLocales(formulario: FormularioRegistro): Map<String, String> =
    if (redesDesdeTexto(formulario[Campo.REDES]) == null) mapOf(Campo.REDES to REDES_MAL_ESCRITAS) else emptyMap()

/** Separa los errores de los campos del formulario; el resto va arriba. */
fun erroresDelRegistro(
    errores: Map<String, String>,
    formulario: FormularioRegistro,
): Pair<Map<String, String>, String?> {
    val (deCampos, otros) = errores.entries.partition { it.key in formulario.valores }
    return deCampos.associate { it.toPair() } to otros.joinToString(" ") { it.value }.ifBlank { null }
}

fun textoVerificado(iso: String?): String =
    if (iso == null) "Sin verificar" else "Verificado el ${fechaDosDigitos(iso)}"

/** «Plan Pro · Activa · vence el 31/01/2027». */
fun textoPlan(convenio: ConvenioPanel): String = listOfNotNull(
    "Plan ${convenio.planNombre}",
    convenio.estadoSuscripcionNombre,
    convenio.suscripcionVence?.let { "vence el ${fechaDosDigitos(it)}" },
).joinToString(" · ")

fun textoPagos(convenio: ConvenioEditor): String =
    if (convenio.pagos == 0) {
        "Sin pagos registrados."
    } else {
        "${convenio.pagos} pago(s) · ${convenio.pagosAprobados} aprobado(s)"
    }

/** Los filtros de una lista de registros; [valores] con los nombres de la API. */
data class FiltrosRegistros(
    val valores: Map<String, String> = emptyMap(),
    val texto: String = "",
    /** Vacío usa el inicial del servidor. */
    val orden: String = "",
    val pagina: Int = 1,
) {
    fun consulta(): Map<String, String> =
        (valores + mapOf("q" to texto, "orden" to orden, "page" to pagina.toString())).filterValues { it.isNotEmpty() }
}
