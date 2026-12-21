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
    /** El reseñado, o el vinculado a la consulta (con la carrera, el que la dicta). */
    val instituto: InstitutoResena? = null,
    /** Solo en consultas; null si no tiene. */
    val carrera: CarreraVinculada? = null,
    /** Imagen o PDF; null si no tiene. */
    val adjunto: AdjuntoPublicacion? = null,
    val puntaje: Int? = null,
    /** `publicada` o, solo para su autor, `pendiente`. */
    val estado: String,
    @SerialName("creada_en") val creadaEn: String,
    @SerialName("cantidad_votos") val cantidadVotos: Int,
    val votada: Boolean = false,
    @SerialName("es_propia") val esPropia: Boolean = false,
    /** Quien pide la guardó (privado). */
    val guardada: Boolean = false,
    @SerialName("ya_denunciada") val yaDenunciada: Boolean = false,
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
    /** La escribió quien pide: la puede editar o eliminar. */
    @SerialName("es_propia") val esPropia: Boolean = false,
    @SerialName("ya_denunciada") val yaDenunciada: Boolean = false,
)

/** Instituto de una reseña (`_InstitutoResena`). */
@Serializable
data class InstitutoResena(val id: Int, val nombre: String)

/** Carrera vinculada a una consulta (`_CarreraVinculada`). */
@Serializable
data class CarreraVinculada(val id: Int, val nombre: String)

/** Carrera que se puede vincular a una consulta, con su instituto. */
@Serializable
data class CarreraConsulta(
    val id: Int,
    val nombre: String,
    @SerialName("instituto_id") val institutoId: Int,
)

/** Schema `Adjunto`: el archivo se pide a [url] con el mismo token. */
@Serializable
data class AdjuntoPublicacion(
    val id: Int,
    val nombre: String,
    /** `image/webp` o `application/pdf`. */
    @SerialName("tipo_contenido") val tipoContenido: String,
    @SerialName("es_imagen") val esImagen: Boolean,
    val url: String,
)

/** Schema `OpcionesComunidad`. */
@Serializable
data class OpcionesComunidad(
    /** Chips de la lista, con «Todas» (`""`) y «Reseñas» (`resenas`). */
    val categorias: List<Opcion>,
    @SerialName("categorias_consulta") val categoriasConsulta: List<Opcion>,
    val ordenes: List<Opcion>,
    val tipos: List<Opcion>,
    val relaciones: List<Opcion>,
    /** Los que se pueden reseñar. */
    val institutos: List<InstitutoResena>,
    /** Los que se pueden vincular a una consulta (con carreras publicadas). */
    @SerialName("institutos_consulta") val institutosConsulta: List<InstitutoResena> = emptyList(),
    @SerialName("carreras_consulta") val carrerasConsulta: List<CarreraConsulta> = emptyList(),
    @SerialName("temas_populares") val temasPopulares: List<String>,
    /** Mínimo del detalle; hoy 1 (se publica al instante, como el sitio). */
    @SerialName("minimo_caracteres") val minimoCaracteres: Int = 1,
    /** Valores válidos de `motivo` al denunciar. */
    @SerialName("motivos_denuncia") val motivosDenuncia: List<String> = emptyList(),
    /** Valor de `categoria` que lista las guardadas (con sesión). */
    @SerialName("filtro_guardadas") val filtroGuardadas: String = "guardadas",
)

/** Schema `NuevaPublicacion`. */
@Serializable
data class NuevaPublicacion(
    val tipo: String,
    val categoria: String = "",
    @SerialName("instituto_id") val institutoId: Int? = null,
    /** Solo consultas, opcional: vincula también su instituto. */
    @SerialName("carrera_id") val carreraId: Int? = null,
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

/** Cuerpo de la denuncia: uno de `motivos_denuncia` y un detalle opcional. */
@Serializable
data class NuevaDenuncia(val motivo: String, val detalle: String = "")

/** `PATCH comunidad/publicaciones/{id}/` en JSON (sin cambiar el archivo). */
@Serializable
data class EdicionPublicacion(
    val titulo: String,
    val texto: String,
    val categoria: String = "",
    @SerialName("quitar_adjunto") val quitarAdjunto: Boolean = false,
)

/** `PATCH comunidad/respuestas/{id}/`. */
@Serializable
data class EdicionRespuesta(val texto: String)

/** Schema `Guardada`. */
@Serializable
data class GuardadaComunidad(val guardada: Boolean)

/** Schema `Denuncia`. */
@Serializable
data class DenunciaComunidad(val nueva: Boolean, val mensaje: String)

/** Schema `AporteEnviado`: el aviso y la publicación al día. */
@Serializable
data class AporteEnviado(val mensaje: String, val publicacion: Publicacion)

/** Schema `Notificacion`: alguien respondió una publicación propia. */
@Serializable
data class NotificacionComunidad(
    val id: Int,
    @SerialName("publicacion_id") val publicacionId: Int,
    @SerialName("publicacion_titulo") val publicacionTitulo: String,
    @SerialName("respuesta_id") val respuestaId: Int,
    /** Alias de quien respondió («Lucía M.»). */
    val actor: String,
    /** Comienzo de la respuesta (hasta 120 caracteres). */
    val extracto: String = "",
    val leida: Boolean = false,
    @SerialName("creada_en") val creadaEn: String,
)

/** `comunidad/notificaciones/sin-leer/` y `…/leidas/`. */
@Serializable
data class SinLeerComunidad(@SerialName("sin_leer") val sinLeer: Int = 0)

/** `comunidad/notificaciones/{id}/leida/`. */
@Serializable
data class NotificacionLeida(
    @SerialName("publicacion_id") val publicacionId: Int,
    @SerialName("sin_leer") val sinLeer: Int = 0,
)
