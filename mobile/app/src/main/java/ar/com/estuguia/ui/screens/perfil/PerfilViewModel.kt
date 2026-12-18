package ar.com.estuguia.ui.screens.perfil

import android.graphics.Bitmap
import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.erroresDeCampo
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.local.Archivos
import ar.com.estuguia.data.model.OpcionesPerfil
import ar.com.estuguia.data.model.PerfilResumen
import ar.com.estuguia.data.model.ResultadoHistorial
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.data.repository.CambiosPerfil
import ar.com.estuguia.data.repository.PerfilRepository
import ar.com.estuguia.data.repository.TestRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.formato.ZONA_ARGENTINA
import ar.com.estuguia.ui.screens.fichas.Aviso
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import retrofit2.HttpException
import java.time.LocalDate

// ---------------------------------------------------------------------
// Textos y reglas de `web/cuenta/perfil.html` y `PerfilForm`
// ---------------------------------------------------------------------
const val PERFIL_GUARDADO = "¡Listo! Guardamos tu perfil."
const val NOMBRE_VACIO = "El nombre no puede quedar vacío."
const val FOTO_MUY_GRANDE = "La foto no puede pesar más de 5 MB."
const val FOTO_ILEGIBLE = "El archivo no es una imagen válida."

/** El sitio recarga la página sin aviso; en la app se confirma con un mensaje. */
const val FOTO_GUARDADA = "Guardamos tu foto."
const val FOTO_QUITADA = "Quitamos tu foto. Ahora se ven tus iniciales."
const val CONFIRMAR_QUITAR_FOTO_TITULO = "¿Quitar tu foto?"
const val CONFIRMAR_QUITAR_FOTO =
    "Vamos a mostrar tus iniciales en su lugar. Podés subir otra foto cuando quieras."
const val CONFIRMAR_BORRAR_RESULTADO = "¿Borrar este resultado? No se puede deshacer."
const val RESULTADO_BORRADO = "Borramos ese resultado, con tus respuestas y la devolución."
const val CONFIRMAR_ELIMINAR = "¿Seguro que querés eliminar tu cuenta? No se puede deshacer."
const val CUENTA_ELIMINADA =
    "Eliminamos tu cuenta y tus datos personales. ¡Gracias por haber usado ESTUGUIA!"

/** En la app no hay barra de descargas del navegador: se avisa al guardar. */
const val DATOS_DESCARGADOS = "Guardamos tus datos en el archivo que elegiste."
const val DATOS_NO_GUARDADOS = "No pudimos guardar el archivo. Probá de nuevo."

/** Como `avatar.TAMANIO_MAXIMO`. */
const val TAMANIO_MAXIMO_FOTO = 5 * 1024 * 1024

/** Los dos formatos de «Descargar mis datos». */
enum class FormatoDatos(val parametro: String, val tipo: String, val extension: String) {
    Json("json", "application/json", "json"),
    Csv("csv", "application/zip", "zip"),
}

/** Como el `Content-Disposition` del backend: `estuguia-mis-datos-20271205.json`. */
fun nombreArchivoMisDatos(formato: FormatoDatos, hoy: LocalDate = LocalDate.now(ZONA_ARGENTINA)): String =
    "estuguia-mis-datos-%04d%02d%02d.%s".format(hoy.year, hoy.monthValue, hoy.dayOfMonth, formato.extension)

/** `{{ sin_leer }} nueva{{ sin_leer|pluralize }}`. */
fun textoNuevas(cantidad: Int): String = if (cantidad == 1) "1 nueva" else "$cantidad nuevas"

/** Igual que `clean_nombre_visible`: sin espacios de más. */
fun normalizarNombreVisible(texto: String): String = texto.trim().split(Regex("\\s+")).filter { it.isNotEmpty() }.joinToString(" ")

/** `clean_nombre`: el único campo obligatorio del formulario. */
fun validarFormulario(formulario: FormularioPerfil): Map<String, String> =
    if (formulario.nombre.isBlank()) mapOf(CAMPO_NOMBRE to NOMBRE_VACIO) else emptyMap()

/** Mensaje de la API (`MAX_AREAS_INTERES`) cuando se quiere marcar una más. */
fun mensajeTopeAreas(maximo: Int) = "Podés elegir hasta $maximo áreas de interés."

/**
 * Marca o desmarca un área. Devuelve la lista nueva, o `null` si ya hay
 * [maximo] marcadas (la API no acepta más).
 */
fun alternarArea(elegidas: List<Int>, area: Int, maximo: Int): List<Int>? = when {
    area in elegidas -> elegidas - area
    elegidas.size >= maximo -> null
    else -> elegidas + area
}

/** Solo estudiantes con cuenta pueden darse de baja (`puede_eliminarse`). */
fun mostrarEliminarCuenta(perfil: PerfilResumen): Boolean = perfil.puedeEliminarse

/** «Mis consultas» no se muestra al lector institucional. */
fun mostrarMisConsultas(perfil: PerfilResumen): Boolean = !perfil.esLectorInstitucional

// --- Contraseña en «Privacidad y seguridad» (`tarjeta_contrasena.html`) --

// Nombres de campo de `POST perfil/contrasena/`.
const val CAMPO_ACTUAL = "actual"
const val CAMPO_NUEVA = "nueva"
const val CAMPO_REPETIDA = "repetida"

/** Mensaje de Django para un campo obligatorio vacío (`es-ar`). */
const val CONTRASENA_REQUERIDA = "Este campo es requerido."

data class FormularioContrasena(
    val actual: String = "",
    val nueva: String = "",
    val repetida: String = "",
)

/**
 * Los `required` del formulario antes de enviar (así no se gasta uno de
 * los 10 intentos por minuto). El resto lo valida el servidor.
 */
fun validarContrasena(formulario: FormularioContrasena, pideActual: Boolean): Map<String, String> = buildMap {
    if (pideActual && formulario.actual.isEmpty()) put(CAMPO_ACTUAL, CONTRASENA_REQUERIDA)
    if (formulario.nueva.isEmpty()) put(CAMPO_NUEVA, CONTRASENA_REQUERIDA)
    if (formulario.repetida.isEmpty()) put(CAMPO_REPETIDA, CONTRASENA_REQUERIDA)
}

/** Título del botón, como la web. */
fun textoBotonContrasena(tieneContrasena: Boolean): String =
    if (tieneContrasena) "Cambiar contraseña" else "Crear contraseña"

/** Bajada de la tarjeta, como la web. */
fun subtituloSeguridad(perfil: PerfilResumen): String = when {
    perfil.tieneContrasena -> "Cambiá la contraseña con la que ingresás a EstuGuía."
    perfil.tieneGoogle ->
        "Tu cuenta está vinculada con Google. Si querés, creá una contraseña para ingresar también con tu email."
    else -> "Si querés, creá una contraseña para ingresar también con tu email."
}

// Nombres de campo de la API (`PATCH perfil/`).
const val CAMPO_NOMBRE = "nombre"
const val CAMPO_NOMBRE_VISIBLE = "nombre_visible"
const val CAMPO_LOCALIDAD = "localidad_id"
const val CAMPO_RANGO = "rango_etario"
const val CAMPO_AREAS = "areas_interes_ids"
const val CAMPO_FOTO = "foto"
const val CAMPO_GENERAL = "general"

data class FormularioPerfil(
    val nombre: String = "",
    val nombreVisible: String = "",
    val localidadId: Int? = null,
    val rangoEtario: String = "",
    val areas: List<Int> = emptyList(),
) {
    fun aCambios() = CambiosPerfil(
        nombre = nombre.trim(),
        nombreVisible = normalizarNombreVisible(nombreVisible),
        localidadId = localidadId,
        rangoEtario = rangoEtario,
        areasInteres = areas,
    )

    companion object {
        fun de(perfil: PerfilResumen) = FormularioPerfil(
            nombre = perfil.nombre,
            nombreVisible = perfil.nombreVisible,
            localidadId = perfil.localidad?.id,
            rangoEtario = perfil.rangoEtario,
            areas = perfil.areasInteres.map { it.id },
        )
    }
}

/** La foto elegida, lista para encuadrar en «Encuadrá tu foto». */
class FotoParaEncuadrar(val imagen: Bitmap)

data class PerfilUiState(
    /** `false` mientras se lee DataStore. */
    val listo: Boolean = false,
    val logueada: Boolean = false,
    val cargando: Boolean = true,
    val error: Boolean = false,
    val perfil: PerfilResumen? = null,
    /** La foto guardada (la baja el repositorio con el perfil). */
    val foto: Bitmap? = null,
    val opciones: OpcionesPerfil? = null,
    val formulario: FormularioPerfil = FormularioPerfil(),
    val errores: Map<String, String> = emptyMap(),
    /** El diálogo de encuadre está abierto con esta foto. */
    val encuadre: FotoParaEncuadrar? = null,
    val guardandoFoto: Boolean = false,
    /** El error del servidor, dentro del diálogo (`data-error-encuadre`). */
    val errorEncuadre: String? = null,
    val confirmarQuitarFoto: Boolean = false,
    val quitandoFoto: Boolean = false,
    val guardando: Boolean = false,
    /** `null` mientras carga (o si falló). */
    val historial: List<ResultadoHistorial>? = null,
    val confirmarBorrar: ResultadoHistorial? = null,
    val borrando: Int? = null,
    val descargando: FormatoDatos? = null,
    val confirmacion: String = "",
    val contrasena: String = "",
    val errorEliminar: String? = null,
    val confirmarEliminar: Boolean = false,
    val eliminando: Boolean = false,
    val formularioContrasena: FormularioContrasena = FormularioContrasena(),
    /** Por campo (`actual`, `nueva`, `repetida`) o [CAMPO_GENERAL] (429, sin red). */
    val erroresContrasena: Map<String, String> = emptyMap(),
    /** El aviso verde de la tarjeta después de guardar. */
    val contrasenaGuardada: String? = null,
    val guardandoContrasena: Boolean = false,
)

sealed interface EventoPerfil {
    data class Mensaje(val aviso: Aviso) : EventoPerfil

    /** La cuenta ya no existe: ir al inicio con el mensaje de despedida. */
    data object CuentaEliminada : EventoPerfil
}

class PerfilViewModel(
    private val authRepository: AuthRepository,
    private val perfilRepository: PerfilRepository,
    private val testRepository: TestRepository,
    private val archivos: Archivos,
) : ViewModel() {

    private val _estado = MutableStateFlow(PerfilUiState())
    val estado: StateFlow<PerfilUiState> = _estado.asStateFlow()

    private val _eventos = Channel<EventoPerfil>(Channel.BUFFERED)
    val eventos: Flow<EventoPerfil> = _eventos.receiveAsFlow()

    init {
        viewModelScope.launch {
            authRepository.sesion.collect { sesion ->
                val antes = _estado.value
                _estado.update {
                    val conSesion = it.copy(listo = true, logueada = sesion != null)
                    // Al salir no queda ninguna contraseña escrita para la próxima cuenta.
                    if (sesion != null) {
                        conSesion
                    } else {
                        conSesion.copy(
                            formularioContrasena = FormularioContrasena(),
                            erroresContrasena = emptyMap(),
                            contrasenaGuardada = null,
                        )
                    }
                }
                if (sesion != null && (!antes.logueada || !antes.listo)) cargar()
            }
        }
        viewModelScope.launch { perfilRepository.foto.collect { foto -> _estado.update { it.copy(foto = foto) } } }
        // La barra superior refresca el perfil al volver a la app: se toma
        // de ahí lo que no es del formulario (consultas sin leer, foto).
        viewModelScope.launch {
            perfilRepository.resumen.collect { resumen ->
                if (resumen != null && _estado.value.perfil != null) _estado.update { it.copy(perfil = resumen) }
            }
        }
    }

    /** Carga inicial o "Reintentar": perfil, opciones e historial. */
    fun cargar() {
        _estado.update { it.copy(cargando = it.perfil == null, error = false) }
        viewModelScope.launch {
            try {
                // `coroutineScope`: si una de las dos falla, el error llega a
                // este `catch`. Un `async` suelto en `launch` cancela a su
                // padre y la excepción cierra la app aunque se atrape el `await`.
                val (datosPerfil, datosOpciones) = coroutineScope {
                    val perfil = async { perfilRepository.cargar() }
                    val opciones = async { perfilRepository.opciones() }
                    perfil.await() to opciones.await()
                }
                _estado.update {
                    it.copy(
                        cargando = false,
                        perfil = datosPerfil,
                        opciones = datosOpciones,
                        formulario = FormularioPerfil.de(datosPerfil),
                        errores = emptyMap(),
                    )
                }
                cargarHistorial()
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                _estado.update { it.copy(cargando = false, error = it.perfil == null) }
            }
        }
    }

    private var vistaUnaVez = false

    /**
     * Al volver a la pantalla, como la web que muestra el historial al día.
     * El formulario no se pisa: puede haber cambios sin guardar (por
     * ejemplo, al volver del selector de fotos).
     */
    fun alVolver() {
        if (!vistaUnaVez) {
            vistaUnaVez = true
            return
        }
        if (_estado.value.perfil != null) viewModelScope.launch { cargarHistorial() }
    }

    private suspend fun cargarHistorial() {
        try {
            val historial = testRepository.historial()
            _estado.update { it.copy(historial = historial) }
        } catch (error: CancellationException) {
            throw error
        } catch (_: Exception) {
            // Se mantiene la lista anterior.
        }
    }

    // --- Formulario --------------------------------------------------

    fun cambiarFormulario(cambio: (FormularioPerfil) -> FormularioPerfil) {
        _estado.update { estado ->
            val nuevo = cambio(estado.formulario)
            // Al corregir un campo se borra su error, como al reenviar.
            val corregidos = listOf(CAMPO_NOMBRE, CAMPO_NOMBRE_VISIBLE, CAMPO_LOCALIDAD, CAMPO_RANGO, CAMPO_AREAS)
                .filter { campo -> valorDe(campo, nuevo) != valorDe(campo, estado.formulario) }
            estado.copy(formulario = nuevo, errores = estado.errores - corregidos.toSet())
        }
    }

    private fun valorDe(campo: String, formulario: FormularioPerfil): Any? = when (campo) {
        CAMPO_NOMBRE -> formulario.nombre
        CAMPO_NOMBRE_VISIBLE -> formulario.nombreVisible
        CAMPO_LOCALIDAD -> formulario.localidadId
        CAMPO_RANGO -> formulario.rangoEtario
        else -> formulario.areas
    }

    fun alternar(area: Int) {
        val maximo = _estado.value.opciones?.maxAreasInteres ?: Int.MAX_VALUE
        val nuevas = alternarArea(_estado.value.formulario.areas, area, maximo)
        if (nuevas == null) {
            _estado.update { it.copy(errores = it.errores + (CAMPO_AREAS to mensajeTopeAreas(maximo))) }
        } else {
            cambiarFormulario { it.copy(areas = nuevas) }
        }
    }

    // --- Foto ----------------------------------------------------------

    /** Como `perfil.js`: se valida y se abre «Encuadrá tu foto». */
    fun elegirFoto(uri: Uri?) {
        if (uri == null) return
        viewModelScope.launch {
            val archivo = archivos.leer(uri, TAMANIO_MAXIMO_FOTO)
            val error = when {
                archivo == null -> FOTO_ILEGIBLE
                archivo.tipo.isNotBlank() && archivo.tipo.lowercase() !in FORMATOS_FOTO -> FOTO_FORMATO_NO_ADMITIDO
                archivo.excedido -> FOTO_MUY_GRANDE
                else -> null
            }
            val imagen = if (error == null && archivo != null) {
                withContext(Dispatchers.Default) { runCatching { imagenParaEncuadrar(archivo.bytes) }.getOrNull() }
            } else {
                null
            }
            _estado.update {
                when {
                    error != null -> it.copy(errores = it.errores + (CAMPO_FOTO to error))
                    imagen == null -> it.copy(errores = it.errores + (CAMPO_FOTO to FOTO_ILEGIBLE))
                    else -> it.copy(
                        encuadre = FotoParaEncuadrar(imagen),
                        errorEncuadre = null,
                        errores = it.errores - CAMPO_FOTO,
                    )
                }
            }
        }
    }

    fun cancelarEncuadre() = _estado.update { if (it.guardandoFoto) it else it.copy(encuadre = null, errorEncuadre = null) }

    /**
     * «Guardar foto»: se sube al instante, como el sitio, sin tocar lo
     * que se haya escrito en el resto del formulario.
     */
    fun guardarFoto(region: RegionFoto) {
        val encuadre = _estado.value.encuadre ?: return
        if (_estado.value.guardandoFoto) return
        _estado.update { it.copy(guardandoFoto = true, errorEncuadre = null) }
        viewModelScope.launch {
            try {
                val bytes = withContext(Dispatchers.Default) { recortarFoto(encuadre.imagen, region) }
                val perfil = perfilRepository.subirFoto("foto.png", "image/png", bytes)
                _estado.update { it.copy(perfil = perfil, encuadre = null) }
                _eventos.send(EventoPerfil.Mensaje(Aviso(FOTO_GUARDADA, TipoMensaje.Exito)))
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                val mensaje = if (error.code() == 400) {
                    error.erroresDeCampo().let { it["detail"] ?: it.values.firstOrNull() } ?: FOTO_ILEGIBLE
                } else {
                    error.mensajeParaUsuario()
                }
                _estado.update { it.copy(errorEncuadre = mensaje) }
            } catch (error: Exception) {
                _estado.update { it.copy(errorEncuadre = error.mensajeParaUsuario()) }
            } finally {
                _estado.update { it.copy(guardandoFoto = false) }
            }
        }
    }

    // «Quitar foto»: directo, con confirmación (`data-quitar-foto`).

    fun pedirQuitarFoto() = _estado.update { it.copy(confirmarQuitarFoto = true) }

    fun cancelarQuitarFoto() = _estado.update { it.copy(confirmarQuitarFoto = false) }

    fun quitarFoto() {
        if (_estado.value.quitandoFoto) return
        _estado.update { it.copy(confirmarQuitarFoto = false, quitandoFoto = true) }
        viewModelScope.launch {
            try {
                val perfil = perfilRepository.quitarFoto()
                _estado.update { it.copy(perfil = perfil, errores = it.errores - CAMPO_FOTO) }
                _eventos.send(EventoPerfil.Mensaje(Aviso(FOTO_QUITADA, TipoMensaje.Exito)))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _eventos.send(EventoPerfil.Mensaje(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error)))
            } finally {
                _estado.update { it.copy(quitandoFoto = false) }
            }
        }
    }

    // --- Guardar -------------------------------------------------------

    /** "Guardar cambios": los datos (la foto ya se guarda desde su diálogo). */
    fun guardar() {
        val estado = _estado.value
        if (estado.guardando || estado.perfil == null) return
        val errores = validarFormulario(estado.formulario)
        if (errores.isNotEmpty()) {
            _estado.update { it.copy(errores = errores) }
            return
        }
        _estado.update { it.copy(guardando = true, errores = emptyMap()) }
        viewModelScope.launch {
            try {
                val perfil = perfilRepository.editar(estado.formulario.aCambios())
                _estado.update { it.copy(perfil = perfil, formulario = FormularioPerfil.de(perfil)) }
                _eventos.send(EventoPerfil.Mensaje(Aviso(PERFIL_GUARDADO, TipoMensaje.Exito)))
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                if (error.code() == 400) {
                    val porCampo = error.erroresDeCampo()
                    val generales = porCampo.filterKeys { it !in CAMPOS_FORMULARIO }.values.joinToString(" ")
                    _estado.update {
                        it.copy(
                            errores = porCampo.filterKeys { campo -> campo in CAMPOS_FORMULARIO } +
                                (if (generales.isNotBlank()) mapOf(CAMPO_GENERAL to generales) else emptyMap()),
                        )
                    }
                } else {
                    _eventos.send(EventoPerfil.Mensaje(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error)))
                }
            } catch (error: Exception) {
                _eventos.send(EventoPerfil.Mensaje(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error)))
            } finally {
                _estado.update { it.copy(guardando = false) }
            }
        }
    }

    // --- Historial del test ------------------------------------------

    fun pedirBorrar(resultado: ResultadoHistorial) = _estado.update { it.copy(confirmarBorrar = resultado) }

    fun cancelarBorrar() = _estado.update { it.copy(confirmarBorrar = null) }

    fun borrar() {
        val resultado = _estado.value.confirmarBorrar ?: return
        _estado.update { it.copy(confirmarBorrar = null, borrando = resultado.id) }
        viewModelScope.launch {
            try {
                testRepository.borrar(resultado.id)
                _estado.update { estado -> estado.copy(historial = estado.historial?.filter { it.id != resultado.id }) }
                _eventos.send(EventoPerfil.Mensaje(Aviso(RESULTADO_BORRADO, TipoMensaje.Exito)))
                cargarHistorial()
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _eventos.send(EventoPerfil.Mensaje(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error)))
            } finally {
                _estado.update { it.copy(borrando = null) }
            }
        }
    }

    // --- Descargar mis datos -----------------------------------------

    /** Se llama con el documento elegido en "Guardar como" (o null si canceló). */
    fun descargar(formato: FormatoDatos, destino: Uri?) {
        if (destino == null || _estado.value.descargando != null) return
        _estado.update { it.copy(descargando = formato) }
        viewModelScope.launch {
            try {
                val bytes = perfilRepository.misDatos(formato.parametro)
                val aviso = if (archivos.escribir(destino, bytes)) {
                    Aviso(DATOS_DESCARGADOS, TipoMensaje.Exito)
                } else {
                    Aviso(DATOS_NO_GUARDADOS, TipoMensaje.Error)
                }
                _eventos.send(EventoPerfil.Mensaje(aviso))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _eventos.send(EventoPerfil.Mensaje(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error)))
            } finally {
                _estado.update { it.copy(descargando = null) }
            }
        }
    }

    // --- Seguridad: cambiar o crear la contraseña ---------------------

    fun editarContrasena(cambio: (FormularioContrasena) -> FormularioContrasena) = _estado.update {
        val nuevo = cambio(it.formularioContrasena)
        // Se borra el error del campo que se tocó, y el general.
        val tocados = buildSet {
            if (nuevo.actual != it.formularioContrasena.actual) add(CAMPO_ACTUAL)
            if (nuevo.nueva != it.formularioContrasena.nueva) add(CAMPO_NUEVA)
            if (nuevo.repetida != it.formularioContrasena.repetida) add(CAMPO_REPETIDA)
        }
        it.copy(
            formularioContrasena = nuevo,
            erroresContrasena = it.erroresContrasena - tocados - CAMPO_GENERAL,
            contrasenaGuardada = null,
        )
    }

    fun guardarContrasena() {
        val estado = _estado.value
        if (estado.guardandoContrasena) return
        val pideActual = estado.perfil?.tieneContrasena == true
        val formulario = estado.formularioContrasena
        val errores = validarContrasena(formulario, pideActual)
        if (errores.isNotEmpty()) {
            _estado.update { it.copy(erroresContrasena = errores, contrasenaGuardada = null) }
            return
        }
        _estado.update { it.copy(guardandoContrasena = true, erroresContrasena = emptyMap(), contrasenaGuardada = null) }
        viewModelScope.launch {
            try {
                val mensaje = perfilRepository.cambiarContrasena(
                    actual = if (pideActual) formulario.actual else "",
                    nueva = formulario.nueva,
                    repetida = formulario.repetida,
                )
                _estado.update { it.copy(formularioContrasena = FormularioContrasena(), contrasenaGuardada = mensaje) }
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                val errores = if (error.code() == 400) {
                    val porCampo = error.erroresDeCampo()
                    val campos = porCampo.filterKeys { it in CAMPOS_CONTRASENA }
                    val otros = porCampo.filterKeys { it !in CAMPOS_CONTRASENA }.values.joinToString(" ")
                    campos + (if (otros.isNotBlank() || campos.isEmpty()) {
                        mapOf(CAMPO_GENERAL to otros.ifBlank { "No pudimos guardar la contraseña. Revisá los datos." })
                    } else {
                        emptyMap()
                    })
                } else {
                    // 429: «Demasiados intentos. Esperá un minuto y volvé a probar.»
                    mapOf(CAMPO_GENERAL to error.mensajeParaUsuario())
                }
                _estado.update { it.copy(erroresContrasena = errores) }
            } catch (error: Exception) {
                _estado.update { it.copy(erroresContrasena = mapOf(CAMPO_GENERAL to error.mensajeParaUsuario())) }
            } finally {
                _estado.update { it.copy(guardandoContrasena = false) }
            }
        }
    }

    // --- Eliminar mi cuenta ------------------------------------------

    fun cambiarConfirmacion(texto: String) = _estado.update { it.copy(confirmacion = texto, errorEliminar = null) }

    fun cambiarContrasena(texto: String) = _estado.update { it.copy(contrasena = texto, errorEliminar = null) }

    /** Como `required` en la web: los dos campos tienen que tener algo. */
    fun pedirEliminar() {
        val estado = _estado.value
        val pideContrasena = estado.perfil?.tieneContrasena == true
        if (estado.confirmacion.isBlank() || (pideContrasena && estado.contrasena.isEmpty())) {
            _estado.update { it.copy(errorEliminar = CAMPOS_REQUERIDOS) }
            return
        }
        _estado.update { it.copy(confirmarEliminar = true) }
    }

    fun cancelarEliminar() = _estado.update { it.copy(confirmarEliminar = false) }

    fun eliminar() {
        val estado = _estado.value
        if (estado.eliminando) return
        _estado.update { it.copy(confirmarEliminar = false, eliminando = true, errorEliminar = null) }
        viewModelScope.launch {
            try {
                perfilRepository.eliminarCuenta(estado.confirmacion, estado.contrasena)
                // Los tokens ya no sirven: se borra la sesión sin avisar al servidor.
                authRepository.olvidarSesion()
                _eventos.send(EventoPerfil.CuentaEliminada)
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                val mensaje = if (error.code() == 400) error.erroresDeCampo()["detail"] else null
                _estado.update { it.copy(errorEliminar = mensaje ?: error.mensajeParaUsuario()) }
            } catch (error: Exception) {
                _estado.update { it.copy(errorEliminar = error.mensajeParaUsuario()) }
            } finally {
                _estado.update { it.copy(eliminando = false, contrasena = "") }
            }
        }
    }

    companion object {
        private val CAMPOS_CONTRASENA = setOf(CAMPO_ACTUAL, CAMPO_NUEVA, CAMPO_REPETIDA)

        private val CAMPOS_FORMULARIO = setOf(CAMPO_NOMBRE, CAMPO_NOMBRE_VISIBLE, CAMPO_LOCALIDAD, CAMPO_RANGO, CAMPO_AREAS)

        /** El mensaje que da el navegador con `required`. */
        const val CAMPOS_REQUERIDOS = "Completá este campo."

        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val contenedor = app.contenedor
                PerfilViewModel(
                    contenedor.authRepository,
                    contenedor.perfilRepository,
                    contenedor.testRepository,
                    contenedor.archivos,
                )
            }
        }
    }
}
