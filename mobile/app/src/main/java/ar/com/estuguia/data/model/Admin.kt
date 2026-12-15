package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** `GET admin/resumen/` (schema `ResumenPanel`): los contadores del panel del equipo. */
@Serializable
data class ResumenPanel(
    val catalogo: ResumenCatalogo,
    val alertas: ResumenAlertas,
    val moderacion: ResumenModeracion,
)

@Serializable
data class ResumenCatalogo(
    val borradores: Int,
    val publicadas: Int,
    /** Borradores sin área, título o duración. */
    val incompletas: Int,
    @SerialName("listas_para_publicar") val listasParaPublicar: Int,
)

@Serializable
data class ResumenAlertas(
    val abiertas: Int,
    /** De las abiertas, las de prioridad alta. */
    val altas: Int,
)

@Serializable
data class ResumenModeracion(
    val pendientes: Int,
    val denunciadas: Int,
    val ocultas: Int,
    val respuestas: Int,
    @SerialName("por_revisar") val porRevisar: Int,
)

/** `GET admin/moderacion/` (schema `Moderacion`): la pestaña Moderación completa. */
@Serializable
data class Moderacion(
    val resumen: ResumenModeracion,
    /** El que aplicó el servidor. */
    val filtro: String,
    val filtros: List<FiltroPanel>,
    val pagina: Int,
    val paginas: Int,
    val publicaciones: List<PublicacionModeracion>,
    val respuestas: List<RespuestaModeracion>,
)

@Serializable
data class FiltroPanel(
    val valor: String,
    val etiqueta: String,
    /** Null en «Publicadas» y «Rechazadas», como la web. */
    val cantidad: Int? = null,
)

@Serializable
data class PublicacionModeracion(
    val id: Int,
    val titulo: String,
    val texto: String,
    /** Alias público («Lucía M.»). */
    val autor: String,
    @SerialName("autor_email") val autorEmail: String,
    @SerialName("relacion_nombre") val relacionNombre: String,
    @SerialName("creada_en") val creadaEn: String,
    @SerialName("tipo_nombre") val tipoNombre: String,
    @SerialName("categoria_nombre") val categoriaNombre: String = "",
    /** `pendiente`, `publicada`, `rechazada` u `oculta`. */
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    val instituto: String? = null,
    val puntaje: Int? = null,
    @SerialName("moderada_por") val moderadaPor: String? = null,
    /** Solo las que falta revisar. */
    val denuncias: List<DenunciaPendiente> = emptyList(),
    /** Los botones que corresponden, en orden (los decide el servidor). */
    val acciones: List<String>,
)

@Serializable
data class DenunciaPendiente(
    val id: Int,
    val motivo: String = "",
    @SerialName("creada_en") val creadaEn: String,
)

@Serializable
data class RespuestaModeracion(
    val id: Int,
    @SerialName("publicacion_titulo") val publicacionTitulo: String,
    val texto: String,
    val autor: String,
    @SerialName("autor_email") val autorEmail: String,
    @SerialName("relacion_nombre") val relacionNombre: String,
    @SerialName("creada_en") val creadaEn: String,
)

@Serializable
data class AccionModeracionRequest(val accion: String)

/** El mensaje de confirmación, el mismo que muestra la web. */
@Serializable
data class ModeracionHecha(val mensaje: String)

/** `GET admin/catalogo/` (schema `RevisionCatalogo`): la pestaña Catálogo completa. */
@Serializable
data class RevisionCatalogo(
    val resumen: ResumenCatalogo,
    val alertas: ResumenAlertas,
    @SerialName("moderacion_por_revisar") val moderacionPorRevisar: Int,
    val estados: List<FiltroPanel>,
    val ordenes: List<Opcion>,
    /** El que aplicó el servidor. */
    val orden: String,
    val pagina: Int,
    val paginas: Int,
    val carreras: List<CarreraRevision>,
)

@Serializable
data class CarreraRevision(
    val id: Int,
    val nombre: String,
    /** Vacío si falta. */
    val titulo: String,
    val instituto: String,
    /** URL o nombre del documento. */
    val fuente: String,
    /** `borrador` o `publicada`. */
    val estado: String,
    /** Datos que faltan para publicarla. */
    val faltan: List<String>,
    /** El botón de la fila: `publicar`, `completar` o `revisar` (lo decide el servidor). */
    val accion: String,
)

@Serializable
data class PublicarCarrerasRequest(val carreras: List<Int>)

/** Uno o más mensajes, los mismos que muestra la web. */
@Serializable
data class PublicacionCarreras(val mensajes: List<MensajePanel>)

@Serializable
data class MensajePanel(
    /** `exito` o `aviso`. */
    val nivel: String,
    val texto: String,
)
