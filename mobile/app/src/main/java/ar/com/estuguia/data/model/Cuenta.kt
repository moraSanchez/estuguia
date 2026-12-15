package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/*
 * Schemas de «Mis favoritos» y «Mis consultas» (`/api/v1/cuenta/`) de
 * `docs/api/openapi.yaml`. Las fechas llegan en ISO 8601.
 */

/** Schema `Referencia`: id y nombre de un instituto o un área. */
@Serializable
data class Referencia(val id: Int, val nombre: String)

/** Schema `CarreraDeCuenta`: carrera de un favorito o una solicitud. */
@Serializable
data class CarreraDeCuenta(
    val id: Int,
    val nombre: String,
    val instituto: Referencia,
    val area: Referencia? = null,
    /** `false` si se dio de baja: la ficha ya no se puede abrir. */
    val publicada: Boolean,
)

/** Schema `Favorito`. */
@Serializable
data class Favorito(
    val id: Int,
    val fecha: String,
    val carrera: CarreraDeCuenta,
)

/** Schema `Solicitud`: una solicitud de información (lead). */
@Serializable
data class Solicitud(
    val id: Int,
    val carrera: CarreraDeCuenta,
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    @SerialName("consentimiento_en") val consentimientoEn: String,
    @SerialName("revocado_en") val revocadoEn: String? = null,
)

/** Respuesta de `POST cuenta/solicitudes/{id}/revocar/`. */
@Serializable
data class SolicitudRevocada(
    /** `false` si el permiso ya estaba revocado. */
    val revocado: Boolean,
    val solicitud: Solicitud,
)

/** Schema `ConsultaLista`: una conversación del listado. */
@Serializable
data class ConsultaLista(
    val id: Int,
    val carrera: CarreraDeCuenta,
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    @SerialName("consentimiento_en") val consentimientoEn: String,
    @SerialName("sin_leer") val sinLeer: Int = 0,
    @SerialName("cantidad_mensajes") val cantidadMensajes: Int = 0,
    @SerialName("ultima_actividad") val ultimaActividad: String,
)

/** Schema `Mensaje`. */
@Serializable
data class Mensaje(
    val id: Int,
    /** `true` si lo escribió la persona (va a la derecha). */
    val propio: Boolean,
    val cuerpo: String,
    @SerialName("creado_en") val creadoEn: String,
    @SerialName("leido_en") val leidoEn: String? = null,
)

/** Schema `ConsultaDetalle`: el hilo con sus mensajes. */
@Serializable
data class ConsultaDetalle(
    val id: Int,
    val carrera: CarreraDeCuenta,
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    @SerialName("consentimiento_en") val consentimientoEn: String,
    @SerialName("revocado_en") val revocadoEn: String? = null,
    @SerialName("visto_en") val vistoEn: String? = null,
    @SerialName("cerrado_en") val cerradoEn: String? = null,
    @SerialName("hilo_abierto") val hiloAbierto: Boolean,
    val mensajes: List<Mensaje>,
)

/** Cuerpo de `POST cuenta/consultas/{id}/mensajes/`. */
@Serializable
data class MensajeNuevo(val cuerpo: String)

/** Respuesta de `POST cuenta/consultas/{id}/cerrar/`. */
@Serializable
data class ConsultaCerrada(
    /** `false` si ya estaba cerrada. */
    val cerrada: Boolean,
    val consulta: ConsultaDetalle,
)
