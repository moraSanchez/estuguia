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
