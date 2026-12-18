package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull

/*
 * Schemas del catálogo de `docs/api/openapi.yaml`. Los decimales llegan
 * como texto (p. ej. `"2.5"`) y las fechas en ISO 8601.
 */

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

/** Schema `AreaConCantidad`: área con sus carreras publicadas. */
@Serializable
data class AreaConCantidad(
    val id: Int,
    val nombre: String,
    @SerialName("codigo_riasec") val codigoRiasec: String,
    val cantidad: Int,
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

/** Schema `Ubicacion`: localidad y partido de la primera sede. */
@Serializable
data class Ubicacion(
    val localidad: String,
    val partido: String,
)

/** Schema `CarreraLista`: un resultado de `GET catalogo/carreras/`. */
@Serializable
data class CarreraLista(
    val id: Int,
    val nombre: String,
    val titulo: String,
    /** Decimal serializado como texto, p. ej. `"2.5"`. */
    @SerialName("duracion_anios") val duracionAnios: String? = null,
    val area: AreaEstudio,
    val instituto: InstitutoResumen,
    val modalidades: List<String>,
    val localidades: List<String>,
    val ubicacion: Ubicacion? = null,
    /** RF18: el dato no se verifica hace más de 6 meses. */
    @SerialName("pendiente_de_actualizacion")
    val pendienteDeActualizacion: Boolean,
    @SerialName("insignia_guardada") val insigniaGuardada: Boolean = false,
    @SerialName("insignia_tendencia") val insigniaTendencia: Boolean = false,
)

/** Schema `CarreraBreve`: destacadas y listas de popularidad. */
@Serializable
data class CarreraBreve(
    val id: Int,
    val nombre: String,
    @SerialName("duracion_anios") val duracionAnios: String? = null,
    val area: AreaEstudio,
    val instituto: InstitutoResumen,
    @SerialName("guardadas_semana") val guardadasSemana: Int? = null,
)

/** Schema `Zona`: CABA, un partido o "CABA y GBA". */
@Serializable
data class Zona(val nombre: String)

/** Schema `Burbuja`: búsqueda sugerida del inicio. */
@Serializable
data class Burbuja(
    val texto: String,
    val etiqueta: String,
    /** `brand`, `emerald`, `indigo`, `amber` o `rose`. */
    val tono: String,
)

/** Respuesta de `GET catalogo/inicio/` (schema `Inicio`). */
@Serializable
data class Inicio(
    @SerialName("total_publicadas") val totalPublicadas: Int,
    val burbujas: List<Burbuja>,
    val areas: List<AreaConCantidad>,
    val destacadas: List<CarreraBreve>,
    @SerialName("mas_guardadas") val masGuardadas: List<CarreraBreve>,
    @SerialName("en_tendencia") val enTendencia: List<CarreraBreve>,
    @SerialName("zona_tendencia") val zonaTendencia: Zona,
    /** Correo del pie de página; vacío si no está configurado. */
    @SerialName("contacto_email") val contactoEmail: String = "",
)

/** Schema `Opcion`. */
@Serializable
data class Opcion(val valor: String, val etiqueta: String)

/** Schema `GrupoFiltro`: un grupo de casillas del buscador. */
@Serializable
data class GrupoFiltro(
    /** Nombre del parámetro: `provincia`, `modalidad`, `duracion`, `turno`, `gestion`. */
    val nombre: String,
    val titulo: String,
    val opciones: List<Opcion>,
)

/** Respuesta de `GET catalogo/filtros/` (schema `Filtros`). */
@Serializable
data class OpcionesBuscador(
    val grupos: List<GrupoFiltro>,
    val areas: List<AreaConCantidad>,
    val ordenes: List<Opcion>,
)

/** Respuesta de `GET catalogo/tendencias/` (schema `Tendencias`). */
@Serializable
data class Tendencias(
    val zona: Zona,
    val carreras: List<CarreraBreve>,
)

// ---------------------------------------------------------------------
// Fichas
// ---------------------------------------------------------------------

/** Schema `Localidad`. */
@Serializable
data class Localidad(
    val id: Int,
    val nombre: String,
    val partido: String,
    val provincia: String,
)

/** Schema `Sede`. */
@Serializable
data class Sede(
    val id: Int,
    val direccion: String,
    val localidad: Localidad,
    val lat: String? = null,
    val lng: String? = null,
)

/** Schema `OfertaSede`: modalidad y turnos de una carrera en una sede. */
@Serializable
data class OfertaSede(
    val id: Int,
    val sede: Sede,
    val modalidad: String,
    @SerialName("modalidad_nombre") val modalidadNombre: String,
    val turnos: String = "",
)

/** Schema `FuenteDato` (RF05). */
@Serializable
data class FuenteDato(
    val tipo: String,
    @SerialName("tipo_nombre") val tipoNombre: String,
    @SerialName("url_o_documento") val urlODocumento: String,
    /** Fecha `AAAA-MM-DD`. */
    @SerialName("fecha_obtencion") val fechaObtencion: String,
)

/** Schema `PeriodoInscripcion`. */
@Serializable
data class PeriodoInscripcion(
    val id: Int,
    @SerialName("ciclo_lectivo") val cicloLectivo: Int,
    @SerialName("fecha_inicio") val fechaInicio: String,
    @SerialName("fecha_fin") val fechaFin: String,
    val abierto: Boolean,
    val fuente: FuenteDato,
)

/** Schema `InstitutoContacto`: instituto con canales oficiales (RF11). */
@Serializable
data class InstitutoContacto(
    val id: Int,
    val nombre: String,
    val gestion: String,
    @SerialName("gestion_nombre") val gestionNombre: String,
    @SerialName("convenio_activo") val convenioActivo: Boolean = false,
    @SerialName("sitio_web") val sitioWeb: String = "",
    @SerialName("email_contacto") val emailContacto: String = "",
    val telefono: String = "",
    @SerialName("redes_sociales") val redesSocialesJson: JsonObject? = null,
) {
    /** Red → URL, en el orden en que llegan. Ignora valores que no son texto. */
    val redesSociales: List<Pair<String, String>>
        get() = redesSocialesJson.orEmpty().mapNotNull { (red, url) ->
            (url as? JsonPrimitive)?.contentOrNull?.takeIf { it.isNotBlank() }?.let { red to it }
        }

    val tieneContacto: Boolean
        get() = sitioWeb.isNotBlank() || emailContacto.isNotBlank() ||
            telefono.isNotBlank() || redesSociales.isNotEmpty()
}

/** Schema `LeadResumen`: solicitud de información vigente. */
@Serializable
data class LeadResumen(
    val id: Int,
    val estado: String,
    @SerialName("consentimiento_en") val consentimientoEn: String,
)

/** Respuesta de `GET catalogo/carreras/{id}/` (schema `CarreraFicha`). */
@Serializable
data class CarreraFicha(
    val id: Int,
    val nombre: String,
    val titulo: String,
    @SerialName("duracion_anios") val duracionAnios: String? = null,
    val requisitos: String = "",
    val area: AreaEstudio,
    val instituto: InstitutoContacto,
    val ofertas: List<OfertaSede>,
    @SerialName("periodos_inscripcion") val periodosInscripcion: List<PeriodoInscripcion>,
    val fuente: FuenteDato,
    @SerialName("verificado_en") val verificadoEn: String? = null,
    @SerialName("pendiente_de_actualizacion") val pendienteDeActualizacion: Boolean,
    @SerialName("insignia_guardada") val insigniaGuardada: Boolean = false,
    @SerialName("insignia_tendencia") val insigniaTendencia: Boolean = false,
    /** null si no supera el umbral de privacidad (RF13). */
    val interesados: Int? = null,
    val umbral: Int = 0,
    @SerialName("acepta_leads") val aceptaLeads: Boolean = false,
    @SerialName("es_favorita") val esFavorita: Boolean = false,
    @SerialName("lead_activo") val leadActivo: LeadResumen? = null,
)

/** Schema `CarreraEnInstituto`. */
@Serializable
data class CarreraEnInstituto(
    val id: Int,
    val nombre: String,
    val titulo: String,
    @SerialName("duracion_anios") val duracionAnios: String? = null,
    val area: AreaEstudio,
)

/** Respuesta de `GET catalogo/institutos/{id}/` (schema `InstitutoFicha`). */
@Serializable
data class InstitutoFicha(
    val id: Int,
    val nombre: String,
    val gestion: String,
    @SerialName("gestion_nombre") val gestionNombre: String,
    @SerialName("convenio_activo") val convenioActivo: Boolean = false,
    @SerialName("sitio_web") val sitioWeb: String = "",
    @SerialName("email_contacto") val emailContacto: String = "",
    val telefono: String = "",
    @SerialName("redes_sociales") val redesSocialesJson: JsonObject? = null,
    val cue: String = "",
    val sedes: List<Sede>,
    val carreras: List<CarreraEnInstituto>,
    @SerialName("verificado_en") val verificadoEn: String? = null,
    @SerialName("pendiente_de_actualizacion") val pendienteDeActualizacion: Boolean,
    /** Total de quienes guardaron alguna de sus carreras, sin umbral (también 0). */
    val interesados: Int = 0,
    val umbral: Int = 0,
    @SerialName("acepta_leads") val aceptaLeads: Boolean = false,
) {
    /** Los mismos datos de contacto que la ficha de carrera. */
    val contacto: InstitutoContacto
        get() = InstitutoContacto(
            id, nombre, gestion, gestionNombre, convenioActivo,
            sitioWeb, emailContacto, telefono, redesSocialesJson,
        )
}

// ---------------------------------------------------------------------
// Favoritos y solicitud de información
// ---------------------------------------------------------------------

/** Respuesta de `POST`/`DELETE catalogo/carreras/{id}/favorito/`. */
@Serializable
data class FavoritoEstado(@SerialName("es_favorita") val esFavorita: Boolean)

/** Cuerpo de `POST catalogo/carreras/{id}/solicitar-informacion/`. */
@Serializable
data class SolicitudInformacionRequest(
    val consentimiento: Boolean,
    val consulta: String = "",
)

/** Respuesta 201/200 de la solicitud de información. */
@Serializable
data class SolicitudCreada(
    val creado: Boolean,
    val lead: LeadResumen,
    /** Modo desarrollo: se registró, pero no salió el correo al instituto. */
    @SerialName("envio_simulado") val envioSimulado: Boolean = false,
)

/** Estados de `Lead.estado` que la app necesita distinguir. */
object EstadoLead {
    const val PENDIENTE = "pendiente"
    const val ENVIADO = "enviado"
    const val VISTO = "visto_por_instituto"
    const val EN_CONVERSACION = "en_conversacion"
    const val CERRADO = "cerrado"
    const val ERROR_ENVIO = "error_envio"
    const val REVOCADO = "revocado"
}
