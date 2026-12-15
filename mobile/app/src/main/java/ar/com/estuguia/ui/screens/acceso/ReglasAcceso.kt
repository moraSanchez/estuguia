package ar.com.estuguia.ui.screens.acceso

import ar.com.estuguia.data.api.parsearCodigoDeError
import ar.com.estuguia.data.api.parsearDetalleDeError
import ar.com.estuguia.data.api.parsearTextoDeError

/*
 * Reglas del ingreso, el registro y la activación por correo, sin Android
 * (se prueban con JUnit). Los textos son los de `cuenta/ingresar.html`,
 * `cuenta/activacion.html`, `cuenta/recuperar.html` y
 * `cuenta/registrarse_google.html` de la web.
 */

const val CODIGO_CUENTA_PENDIENTE = "cuenta_pendiente"

/** Espera entre reenvíos si el backend no la informa (`ACTIVACION_REENVIO_SEGUNDOS`). */
const val ESPERA_REENVIO_SEGUNDOS = 60

/** Validez del enlace si el backend no la informa (`ACTIVACION_VALIDEZ_HORAS`). */
const val VALIDEZ_ENLACE_HORAS = 24

const val MENSAJE_EMAIL_INVALIDO = "Ingresá un correo electrónico válido."
const val MENSAJE_LOGIN_INVALIDO = "El email o la contraseña no son válidos. Por favor, revisá los datos."
const val MENSAJE_MAYOR_18 = "ESTUGUIA es solo para personas mayores de 18 años."
const val MENSAJE_TERMINOS = "Tenés que aceptar los Términos y Condiciones."

/** Como `messages.success` de `recuperar_contrasena` en la web. */
const val MENSAJE_RECUPERACION_ENVIADA =
    "Si el email está registrado, te enviamos un enlace para restablecer la contraseña."

/** Como `_ingresar_con_identidad` de la web al crear la cuenta con Google. */
const val MENSAJE_CUENTA_GOOGLE_CREADA = "¡Cuenta creada! Completá tu perfil."

private val FORMATO_EMAIL = Regex("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")

fun esEmailValido(email: String): Boolean = FORMATO_EMAIL.matches(email.trim())

/** Error del login para mostrar; [emailPendiente] si la cuenta espera la activación. */
data class ErrorDeIngreso(val mensaje: String, val emailPendiente: String? = null)

/**
 * Lee un error HTTP de `POST auth/login/`. Devuelve null si no es de
 * credenciales (sin conexión, 429, 5xx): ahí va el mensaje genérico.
 */
fun leerErrorDeLogin(codigoHttp: Int, cuerpo: String?, emailIngresado: String): ErrorDeIngreso? =
    when {
        codigoHttp == 403 && parsearCodigoDeError(cuerpo) == CODIGO_CUENTA_PENDIENTE -> ErrorDeIngreso(
            mensaje = parsearDetalleDeError(cuerpo) ?: MENSAJE_LOGIN_INVALIDO,
            emailPendiente = parsearTextoDeError(cuerpo, "email") ?: emailIngresado.trim().lowercase(),
        )
        codigoHttp == 400 || codigoHttp == 401 -> ErrorDeIngreso(parsearDetalleDeError(cuerpo) ?: MENSAJE_LOGIN_INVALIDO)
        else -> null
    }

/** `true` si el 400 del registro es por un registro que espera la activación. */
fun esRegistroPendiente(cuerpo: String?): Boolean = parsearCodigoDeError(cuerpo) == CODIGO_CUENTA_PENDIENTE

/** Título de la caja ámbar: login o registro, como `ingresar.html`. */
fun tituloCuentaPendiente(enRegistro: Boolean): String =
    if (enRegistro) "Ya empezaste el registro con este correo." else "Todavía no activaste tu cuenta."

/**
 * Botón de reenvío de `activacion.html`: mientras corre la espera dice
 * «Reenviar en N s» y no se puede tocar.
 */
fun textoBotonReenvio(faltanSegundos: Int): String =
    if (faltanSegundos > 0) "Reenviar en $faltanSegundos s" else "Reenviar el correo de verificación"

/** Errores de las casillas de «Un paso más» (Google), con los textos del registro. */
fun validarDeclaraciones(declaraMayor18: Boolean, aceptaTerminos: Boolean): DeclaracionesFaltantes =
    DeclaracionesFaltantes(
        mayor18 = MENSAJE_MAYOR_18.takeUnless { declaraMayor18 },
        terminos = MENSAJE_TERMINOS.takeUnless { aceptaTerminos },
    )

data class DeclaracionesFaltantes(val mayor18: String? = null, val terminos: String? = null) {
    val ok: Boolean get() = mayor18 == null && terminos == null
}

/** Lo que muestra «Revisá tu correo» (`activacion.html`, estado `enviada`). */
data class AvisoActivacion(
    val email: String,
    val esperaSegundos: Int = ESPERA_REENVIO_SEGUNDOS,
    val validezHoras: Int = VALIDEZ_ENLACE_HORAS,
)

/** Mensajes de Django (es-ar) para el `EmailField` de `RecuperarContrasenaForm`. */
const val MENSAJE_CAMPO_REQUERIDO = "Este campo es requerido."
const val MENSAJE_EMAIL_DJANGO = "Introduzca una dirección de correo electrónico válida."

/** Error del campo «Email de tu cuenta» de `recuperar.html`, o null si está bien. */
fun validarEmailRecuperacion(email: String): String? = when {
    email.isBlank() -> MENSAJE_CAMPO_REQUERIDO
    !esEmailValido(email) -> MENSAJE_EMAIL_DJANGO
    else -> null
}
