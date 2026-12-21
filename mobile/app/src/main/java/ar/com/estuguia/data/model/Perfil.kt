package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * `GET perfil/` (schema `Perfil`): la barra superior (como
 * `parciales/nav.html`) y el formulario de «Mi perfil».
 */
@Serializable
data class PerfilResumen(
    val id: Int,
    val email: String,
    val nombre: String,
    @SerialName("nombre_visible") val nombreVisible: String = "",
    val rol: String = "estudiante",
    val localidad: Localidad? = null,
    /** Vacío: «Prefiero no decirlo». */
    @SerialName("rango_etario") val rangoEtario: String = "",
    @SerialName("areas_interes") val areasInteres: List<AreaEstudio> = emptyList(),
    @SerialName("tiene_google") val tieneGoogle: Boolean = false,
    @SerialName("tiene_contrasena") val tieneContrasena: Boolean = true,
    @SerialName("nombre_para_mostrar") val nombreParaMostrar: String,
    val iniciales: String,
    @SerialName("tiene_avatar") val tieneAvatar: Boolean = false,
    /** Cambia con cada foto (0 = sin foto). */
    @SerialName("avatar_version") val avatarVersion: Int = 0,
    @SerialName("consultas_sin_leer") val consultasSinLeer: Int = 0,
    /** Respuestas sin leer en publicaciones propias (punto de «Comunidad»). */
    @SerialName("comunidad_sin_leer") val comunidadSinLeer: Int = 0,
    @SerialName("es_equipo") val esEquipo: Boolean = false,
    @SerialName("puede_eliminarse") val puedeEliminarse: Boolean = false,
) {
    val esLectorInstitucional: Boolean get() = rol == ROL_LECTOR_INSTITUCIONAL

    companion object {
        const val ROL_LECTOR_INSTITUCIONAL = "lector_institucional"
    }
}

/** `GET perfil/opciones/`. */
@Serializable
data class OpcionesPerfil(
    val localidades: List<Localidad>,
    val areas: List<AreaEstudio>,
    @SerialName("rangos_etarios") val rangosEtarios: List<Opcion>,
    @SerialName("max_areas_interes") val maxAreasInteres: Int,
    @SerialName("frase_confirmacion") val fraseConfirmacion: String,
)

/**
 * `POST perfil/contrasena/` («Privacidad y seguridad» del perfil). `actual` solo cuenta
 * si `tiene_contrasena` es true; con una cuenta solo de Google se ignora.
 */
@Serializable
data class ContrasenaRequest(
    val actual: String = "",
    val nueva: String,
    val repetida: String,
)

/** Respuesta de `POST perfil/contrasena/`: el aviso y el perfil al día. */
@Serializable
data class CambioContrasena(val mensaje: String, val perfil: PerfilResumen)

/** `POST perfil/eliminar-cuenta/`. */
@Serializable
data class EliminarCuentaRequest(
    val confirmacion: String,
    val contrasena: String = "",
)
