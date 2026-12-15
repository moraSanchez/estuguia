package ar.com.estuguia.ui.navigation

import androidx.compose.runtime.Stable
import androidx.compose.runtime.staticCompositionLocalOf

/**
 * Acciones de navegación que comparten las pantallas, como los enlaces de
 * la web (`{% url 'web:...' %}`). La implementa [EstuGuiaNavHost].
 */
@Stable
interface Navegacion {
    /** Hay sesión iniciada (si no, es una invitada). */
    val logueada: Boolean

    /** Correo de contacto del pie de página; vacío si no hay. */
    val contactoEmail: String

    fun inicio()
    /** `turno` y `modalidad`: las preferencias del test (`buscar/?area=…&turno=…`). */
    fun buscar(texto: String? = null, area: Int? = null, turno: String? = null, modalidad: String? = null)
    fun fichaCarrera(id: Int)
    fun fichaInstituto(id: Int)
    fun test()

    /** El resultado del test: guardado (`id`) o el último sin cuenta (`null`). */
    fun resultadoTest(id: Int?)

    /** "Repetir test": vuelve a la presentación del test (no al resultado). */
    fun repetirTest()
    fun comunidad()
    fun perfil()
    fun favoritos()
    fun consultas()

    /** El hilo de una consulta (`mis-consultas/<id>/`). */
    fun consulta(id: Int)

    /** La flecha del hilo: vuelve al listado de «Mis consultas». */
    fun volverAConsultas()
    fun ingresar()
    fun registrarse()

    /**
     * Sin sesión, como `_pedir_ingreso` de la web: muestra el mensaje y
     * lleva al login; al ingresar vuelve a la pantalla de antes.
     */
    fun pedirIngreso(mensaje: String)
}

val LocalNavegacion = staticCompositionLocalOf<Navegacion> {
    error("Falta proveer LocalNavegacion")
}
