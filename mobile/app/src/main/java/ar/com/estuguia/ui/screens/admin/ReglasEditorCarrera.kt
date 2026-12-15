package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.CarreraEditor
import ar.com.estuguia.ui.formato.ZONA_ARGENTINA
import ar.com.estuguia.ui.formato.numeroDecimal
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import java.time.LocalDate

// Textos y reglas de `web/panel_carrera.html`. La validación la hace el
// servidor, con el mismo formulario que la web.

const val REVISAR_CAMPOS = "Revisá los campos marcados."
const val SIN_AREA = "Sin área (no se puede publicar)"
const val SALIR_SIN_GUARDAR = "Tenés cambios sin guardar. ¿Salir igual?"

/** Los campos del formulario, con su nombre en la API y en orden de aparición. */
enum class CampoCarrera(val clave: String) {
    Nombre("nombre"),
    Titulo("titulo"),
    Area("area"),
    Duracion("duracion_anios"),
    Requisitos("requisitos"),
    Fuente("fuente"),
    NuevaFuenteTipo("nueva_fuente_tipo"),
    NuevaFuenteUrl("nueva_fuente_url"),
    NuevaFuenteFecha("nueva_fuente_fecha"),
}

private val CAMPOS_FUENTE_NUEVA =
    setOf(CampoCarrera.NuevaFuenteTipo, CampoCarrera.NuevaFuenteUrl, CampoCarrera.NuevaFuenteFecha)

data class FormularioCarrera(
    val nombre: String = "",
    val titulo: String = "",
    val area: Int? = null,
    /** Como se escribe: `3` o `2,5`. */
    val duracion: String = "",
    val requisitos: String = "",
    val fuente: Int? = null,
    val nuevaFuenteTipo: String = "",
    val nuevaFuenteUrl: String = "",
    /** `AAAA-MM-DD`. */
    val nuevaFuenteFecha: String = "",
    val ofertas: List<FilaOferta> = emptyList(),
    val periodos: List<FilaPeriodo> = emptyList(),
) {
    fun valorDe(campo: CampoCarrera): Any? = when (campo) {
        CampoCarrera.Nombre -> nombre
        CampoCarrera.Titulo -> titulo
        CampoCarrera.Area -> area
        CampoCarrera.Duracion -> duracion
        CampoCarrera.Requisitos -> requisitos
        CampoCarrera.Fuente -> fuente
        CampoCarrera.NuevaFuenteTipo -> nuevaFuenteTipo
        CampoCarrera.NuevaFuenteUrl -> nuevaFuenteUrl
        CampoCarrera.NuevaFuenteFecha -> nuevaFuenteFecha
    }

    /**
     * El cuerpo del `PATCH`: un dato vacío se manda igual, para poder
     * borrarlo. De las listas van solo las filas distintas de [original].
     */
    fun aCambios(publicar: Boolean, original: FormularioCarrera): JsonObject = buildJsonObject {
        put("nombre", JsonPrimitive(nombre))
        put("titulo", JsonPrimitive(titulo))
        put("area", area?.let { JsonPrimitive(it) } ?: JsonNull)
        put("duracion_anios", JsonPrimitive(duracion.trim().replace(',', '.')))
        put("requisitos", JsonPrimitive(requisitos))
        put("fuente", fuente?.let { JsonPrimitive(it) } ?: JsonNull)
        put("nueva_fuente_tipo", JsonPrimitive(nuevaFuenteTipo))
        put("nueva_fuente_url", JsonPrimitive(nuevaFuenteUrl))
        put("nueva_fuente_fecha", JsonPrimitive(nuevaFuenteFecha))
        put("publicar", JsonPrimitive(publicar))
        filasCambiadas(ofertas, original.ofertas).let { if (it.isNotEmpty()) put("ofertas", cuerpoDeFilas(it)) }
        filasCambiadas(periodos, original.periodos).let { if (it.isNotEmpty()) put("periodos", cuerpoDeFilas(it)) }
    }

    companion object {
        /** Lo guardado; la fecha de una fuente nueva arranca en hoy, como en la web. */
        fun de(carrera: CarreraEditor, hoy: LocalDate = LocalDate.now(ZONA_ARGENTINA)) = FormularioCarrera(
            nombre = carrera.nombre,
            titulo = carrera.titulo,
            area = carrera.area,
            duracion = numeroDecimal(carrera.duracionAnios),
            requisitos = carrera.requisitos,
            fuente = carrera.fuente.id,
            nuevaFuenteFecha = hoy.toString(),
            ofertas = carrera.ofertas.map(FilaOferta::de),
            periodos = carrera.periodos.map(FilaPeriodo::de),
        )
    }
}

/** Los campos que cambiaron entre dos versiones: se les borra el error. */
fun camposDistintos(antes: FormularioCarrera, ahora: FormularioCarrera): Set<CampoCarrera> =
    CampoCarrera.entries.filter { antes.valorDe(it) != ahora.valorDe(it) }.toSet()

/** Separa los errores del 400 por campo; el resto va arriba del formulario. */
fun erroresDelEditor(errores: Map<String, String>): Pair<Map<CampoCarrera, String>, String?> {
    val porCampo = CampoCarrera.entries.mapNotNull { campo -> errores[campo.clave]?.let { campo to it } }.toMap()
    val claves = CampoCarrera.entries.map { it.clave }.toSet()
    val generales = errores.filterKeys { it !in claves }.values.joinToString(" ")
    return porCampo to generales.ifBlank { null }
}

/** Un error en la fuente nueva la deja desplegada, para que se vea. */
fun abreFuenteNueva(errores: Set<CampoCarrera>): Boolean = errores.any { it in CAMPOS_FUENTE_NUEVA }

/** El aviso ámbar de arriba; nada si está completa o ya publicada. */
fun textoFaltan(carrera: CarreraEditor): String? =
    if (carrera.faltan.isEmpty() || carrera.estado == "publicada") {
        null
    } else {
        "Para publicarla falta: ${carrera.faltan.joinToString(", ")}. Completalo abajo y tocá «Guardar y publicar»."
    }

fun textoPublicar(carrera: CarreraEditor): String =
    if (carrera.estado == "publicada") "Guardar y marcar verificada hoy" else "Guardar y publicar"

fun textoConfirmarBaja(carrera: CarreraEditor): String =
    "¿Dar de baja «${carrera.nombre}»? Deja de mostrarse en el sitio (no se borra)."
