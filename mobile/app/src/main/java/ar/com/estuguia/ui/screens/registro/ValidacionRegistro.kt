package ar.com.estuguia.ui.screens.registro

/**
 * Campos del formulario de registro. `clave` es el nombre del campo en la
 * API (`POST auth/registro/`), para ubicar los errores que devuelve el
 * backend. El apellido no existe en la API: se manda junto al nombre.
 */
enum class CampoRegistro(val clave: String?) {
    Nombre("nombre"),
    Apellido(null),
    Email("email"),
    Password("password"),
    Mayor18("declara_mayor_18"),
    Terminos("acepta_terminos"),
    ;

    companion object {
        fun desdeClave(clave: String): CampoRegistro? = entries.firstOrNull { it.clave == clave }
    }
}

data class DatosRegistro(
    val nombre: String = "",
    val apellido: String = "",
    val email: String = "",
    val password: String = "",
    val declaraMayor18: Boolean = false,
    val aceptaTerminos: Boolean = false,
) {
    /** Lo que se guarda en `Usuario.nombre`, igual que el registro web. */
    val nombreCompleto: String
        get() = "${nombre.trim()} ${apellido.trim()}".trim()
}

/** Largo máximo de `Usuario.nombre` en el backend. */
const val MAX_NOMBRE = 150

/** Mínimo de `MinimumLengthValidator` de Django (valor por defecto). */
const val MIN_PASSWORD = 8

private val FORMATO_EMAIL = Regex("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")

/**
 * Validación local antes de llamar a la API, con los mismos mensajes que
 * el backend. El servidor valida además que el correo exista y que la
 * contraseña no sea común ni parecida al nombre o al correo.
 */
fun validarRegistro(datos: DatosRegistro): Map<CampoRegistro, String> = buildMap {
    if (datos.nombre.isBlank()) put(CampoRegistro.Nombre, "Ingresá tu nombre.")
    if (datos.apellido.isBlank()) put(CampoRegistro.Apellido, "Ingresá tu apellido.")
    if (datos.nombreCompleto.length > MAX_NOMBRE) {
        put(CampoRegistro.Nombre, "El nombre y el apellido no pueden superar los $MAX_NOMBRE caracteres.")
    }
    if (!FORMATO_EMAIL.matches(datos.email.trim())) {
        put(CampoRegistro.Email, "Ingresá un correo electrónico válido.")
    }
    when {
        datos.password.length < MIN_PASSWORD ->
            put(CampoRegistro.Password, "La contraseña debe tener al menos $MIN_PASSWORD caracteres.")
        datos.password.all { it.isDigit() } ->
            put(CampoRegistro.Password, "La contraseña no puede tener solo números.")
    }
    if (!datos.declaraMayor18) {
        put(CampoRegistro.Mayor18, "ESTUGUIA es solo para personas mayores de 18 años.")
    }
    if (!datos.aceptaTerminos) {
        put(CampoRegistro.Terminos, "Tenés que aceptar los Términos y Condiciones.")
    }
}
