package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Respuesta paginada estándar de DRF (`count`, `next`, `previous`, `results`). */
@Serializable
data class Paginado<T>(
    val count: Int,
    val next: String? = null,
    val previous: String? = null,
    val results: List<T>,
)

/** Schema `AreaEstudio`. */
@Serializable
data class AreaEstudio(
    val id: Int,
    val nombre: String,
    @SerialName("codigo_riasec") val codigoRiasec: String,
)

/** Schema `InstitutoResumen`. */
@Serializable
data class InstitutoResumen(
    val id: Int,
    val nombre: String,
    val gestion: String,
    @SerialName("gestion_nombre") val gestionNombre: String,
    @SerialName("convenio_activo") val convenioActivo: Boolean = false,
)

/** Schema `CarreraLista`: un resultado de `GET catalogo/carreras/`. */
@Serializable
data class CarreraLista(
    val id: Int,
    val nombre: String,
    val titulo: String,
    /** Decimal serializado como texto, p. ej. `"2.5"`. */
    @SerialName("duracion_anios") val duracionAnios: String,
    val area: AreaEstudio,
    val instituto: InstitutoResumen,
    val modalidades: List<String>,
    val localidades: List<String>,
    /** RF18: el dato no se verifica hace más de 6 meses. */
    @SerialName("pendiente_de_actualizacion")
    val pendienteDeActualizacion: Boolean,
)
