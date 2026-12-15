package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// DTO del test vocacional (`/api/v1/test/`). Ver `docs/api/openapi.yaml`.

@Serializable
data class Pregunta(
    /** Posición en [RespuestasTest.respuestas]. */
    val indice: Int,
    val texto: String,
)

@Serializable
data class OpcionEscala(val valor: Int, val etiqueta: String)

@Serializable
data class OpcionTest(val valor: String, val etiqueta: String)

@Serializable
data class Cuestionario(
    val version: Int? = null,
    val total: Int,
    val bloques: List<List<Pregunta>>,
    val escala: List<OpcionEscala>,
    val turnos: List<OpcionTest>,
    val modalidades: List<OpcionTest>,
    @SerialName("ia_restantes") val iaRestantes: Int,
    @SerialName("limite_ia") val limiteIa: Int,
    @SerialName("whatsapp_orientacion") val whatsappOrientacion: String,
)

@Serializable
data class RespuestasTest(
    val version: Int?,
    val respuestas: List<Int>,
    val gusta: String = "",
    val evitar: String = "",
    val zona: String = "",
    val turno: String = "",
    val modalidad: String = "",
)

@Serializable
data class FichaInvitada(val ficha: String)

@Serializable
data class Dimension(
    val letra: String,
    val nombre: String,
    @SerialName("le_gusta") val leGusta: String,
    val puntaje: Int,
    /** Es una letra del código. */
    val destacada: Boolean,
)

@Serializable
data class AreaAfin(
    @SerialName("area_id") val areaId: Int,
    val nombre: String,
    val codigo: String,
    val afinidad: Int,
    @SerialName("por_que") val porQue: String,
)

@Serializable
data class CarreraTestBreve(
    val id: Int,
    val nombre: String,
    val instituto: Referencia,
)

@Serializable
data class CarreraRecomendada(
    val carrera: CarreraTestBreve,
    val motivo: String,
    /** `false`: «En revisión», sin ficha. */
    val publicada: Boolean,
    @SerialName("area_id") val areaId: Int? = null,
    val area: String,
    val modalidades: List<String>,
    val turnos: List<String>,
)

@Serializable
data class Resultado(
    val codigo: String,
    val puntajes: Map<String, Int>,
    val dimensiones: List<Dimension>,
    @SerialName("es_ia") val esIa: Boolean,
    val titulo: String,
    val resumen: String,
    val fortalezas: List<String>,
    @SerialName("proximos_pasos") val proximosPasos: List<String>,
    val areas: List<AreaAfin>,
    val carreras: List<CarreraRecomendada>,
    /** Preferencias de cursada, para los enlaces al buscador. */
    val turno: String,
    val modalidad: String,
)

@Serializable
data class ResultadoTest(
    /** `null` sin sesión: no se guarda en la base. */
    val id: Int? = null,
    val fecha: String,
    val guardado: Boolean,
    /** Solo sin sesión: se guarda en el teléfono para regenerar. */
    val ficha: String? = null,
    @SerialName("puede_regenerar") val puedeRegenerar: Boolean,
    @SerialName("ia_restantes") val iaRestantes: Int,
    @SerialName("whatsapp_orientacion") val whatsappOrientacion: String,
    val resultado: Resultado,
)

@Serializable
data class Regeneracion(
    val regenerado: Boolean,
    val mensaje: String,
    /** `exito` o `info`. */
    val tipo: String,
    val test: ResultadoTest,
)

@Serializable
data class ResultadoHistorial(
    val id: Int,
    val fecha: String,
    val codigo: String,
    @SerialName("areas_texto") val areasTexto: String,
    @SerialName("con_ia") val conIa: Boolean,
)
