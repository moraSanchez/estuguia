package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Lo que la app usa de `GET perfil/` (schema `Perfil`) por ahora: los
 * datos de la barra superior, igual que `parciales/nav.html`. El resto
 * del perfil llega con su bloque.
 */
@Serializable
data class PerfilResumen(
    val id: Int,
    val email: String,
    val nombre: String,
    @SerialName("nombre_para_mostrar") val nombreParaMostrar: String,
    val iniciales: String,
    @SerialName("tiene_avatar") val tieneAvatar: Boolean = false,
    @SerialName("consultas_sin_leer") val consultasSinLeer: Int = 0,
)
