package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Schema `Publicacion`: consulta del foro o reseña de un instituto. */
@Serializable
data class Publicacion(
    val id: Int,
    /** `consulta` o `resena`. */
    val tipo: String,
    val categoria: String = "",
    @SerialName("categoria_nombre") val categoriaNombre: String = "",
    val relacion: String,
    @SerialName("relacion_nombre") val relacionNombre: String,
    /** Alias público («Lucía M.»). */
    val autor: String,
    /** URL de su foto de perfil; null si no tiene (se ven las iniciales). */
    @SerialName("autor_foto") val autorFoto: String? = null,
    val titulo: String,
    val texto: String,
    val instituto: InstitutoResena? = null,
    val puntaje: Int? = null,
    /** `publicada` o, solo para su autor, `pendiente`. */
    val estado: String,
    @SerialName("creada_en") val creadaEn: String,
    @SerialName("cantidad_votos") val cantidadVotos: Int,
    val votada: Boolean = false,
    @SerialName("es_propia") val esPropia: Boolean = false,
    val respuestas: List<RespuestaComunidad> = emptyList(),
) {
    val esResena: Boolean get() = tipo == TIPO_RESENA
    val publicada: Boolean get() = estado == ESTADO_PUBLICADA

    companion object {
        const val TIPO_CONSULTA = "consulta"
        const val TIPO_RESENA = "resena"
        const val ESTADO_PUBLICADA = "publicada"
        const val ESTADO_PENDIENTE = "pendiente"
    }
}

/** Schema `RespuestaComunidad`. */
@Serializable
data class RespuestaComunidad(
    val id: Int,
    val autor: String,
    /** URL de su foto de perfil; null si no tiene (se ven las iniciales). */
    @SerialName("autor_foto") val autorFoto: String? = null,
    val relacion: String,
    @SerialName("relacion_nombre") val relacionNombre: String,
    val texto: String,
    val estado: String,
    @SerialName("creada_en") val creadaEn: String,
)

/** Instituto de una reseña (`_InstitutoResena`). */
@Serializable
data class InstitutoResena(val id: Int, val nombre: String)

/** Schema `OpcionesComunidad`. */
@Serializable
data class OpcionesComunidad(
    /** Chips de la lista, con «Todas» (`""`) y «Reseñas» (`resenas`). */
    val categorias: List<Opcion>,
    @SerialName("categorias_consulta") val categoriasConsulta: List<Opcion>,
    val ordenes: List<Opcion>,
    val tipos: List<Opcion>,
    val relaciones: List<Opcion>,
    val institutos: List<InstitutoResena>,
    @SerialName("temas_populares") val temasPopulares: List<String>,
    /** Mínimo del detalle; hoy 1 (se publica al instante, como el sitio). */
    @SerialName("minimo_caracteres") val minimoCaracteres: Int = 1,
)

/** Schema `NuevaPublicacion`. */
@Serializable
data class NuevaPublicacion(
    val tipo: String,
    val categoria: String = "",
    @SerialName("instituto_id") val institutoId: Int? = null,
    val puntaje: Int? = null,
    val titulo: String,
    val texto: String,
    val relacion: String,
    val normas: Boolean,
)

/** Schema `NuevaRespuesta`. */
@Serializable
data class NuevaRespuesta(val texto: String, val relacion: String)

/** Schema `Voto`. */
@Serializable
data class VotoComunidad(
    val votada: Boolean,
    @SerialName("cantidad_votos") val cantidadVotos: Int,
)

/** Cuerpo de la denuncia: uno de `MOTIVOS_DENUNCIA`. */
@Serializable
data class NuevaDenuncia(val motivo: String)

/** Schema `Denuncia`. */
@Serializable
data class DenunciaComunidad(val nueva: Boolean, val mensaje: String)

/** Schema `AporteEnviado`: el aviso y la publicación al día. */
@Serializable
data class AporteEnviado(val mensaje: String, val publicacion: Publicacion)
