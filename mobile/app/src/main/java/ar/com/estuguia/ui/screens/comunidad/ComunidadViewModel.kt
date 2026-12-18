package ar.com.estuguia.ui.screens.comunidad

import android.graphics.Bitmap
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.erroresDeCampo
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.InstitutoResena
import ar.com.estuguia.data.model.NuevaPublicacion
import ar.com.estuguia.data.model.OpcionesComunidad
import ar.com.estuguia.data.model.Publicacion
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.data.repository.ComunidadRepository
import ar.com.estuguia.data.repository.FiltrosComunidad
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.screens.fichas.Aviso
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException
import java.text.Normalizer

// ---------------------------------------------------------------------
// Textos y reglas de `web/comunidad.html`, `PublicacionForm` y
// `apps.comunidad.services`
// ---------------------------------------------------------------------
const val POR_PAGINA_COMUNIDAD = 10

/** Mensaje de Django para un campo obligatorio vacío (`es-ar`). */
const val CAMPO_REQUERIDO = "Este campo es requerido."
const val ELEGI_CATEGORIA = "Elegí una categoría."
const val ELEGI_INSTITUTO = "Elegí el instituto que reseñás."
const val ELEGI_PUNTAJE = "Elegí un puntaje de 1 a 5."
const val ESCRIBI_RESPUESTA = "Escribí una respuesta."
const val LARGO_MAXIMO_TITULO = 120
const val MINIMO_RESPUESTA = 5

/** Mínimo del detalle hasta que llega `comunidad/opciones/` (`minimo_caracteres`). */
const val MINIMO_PUBLICACION = 1

/** `MinLengthValidator` de Django en `es-ar`. */
fun textoMuyCorto(minimo: Int, largo: Int) =
    "Asegúrese de que este valor tenga como mínimo $minimo caracteres (tiene $largo)."

/** `{{ n }} respuesta{{ n|pluralize }}`. */
fun textoRespuestas(cantidad: Int) = if (cantidad == 1) "1 respuesta" else "$cantidad respuestas"

/** El título del diálogo cambia con el tipo, como `comunidad.js`. */
fun tituloFormulario(tipo: String) =
    if (tipo == Publicacion.TIPO_RESENA) "Escribir reseña" else "Crear consulta"

/** Páginas de 10 (`Paginator(publicaciones, 10)`). */
fun paginasDe(cantidad: Int) = maxOf(1, (cantidad + POR_PAGINA_COMUNIDAD - 1) / POR_PAGINA_COMUNIDAD)

/** Se vota, responde y denuncia solo lo publicado. */
fun puedeInteractuar(publicacion: Publicacion) = publicacion.publicada

/** «Denunciar»: publicada, con sesión y que no sea propia. */
fun puedeDenunciar(publicacion: Publicacion, logueada: Boolean) =
    publicacion.publicada && logueada && !publicacion.esPropia

/** Motivos del diálogo «Denunciar» (`MOTIVOS_DENUNCIA`), en el orden del sitio. */
val MOTIVOS_DENUNCIA = listOf(
    "Datos personales de terceros",
    "Insultos o agresión",
    "Publicidad / Spam",
    "Información falsa o fuera de tema",
)

/** Iniciales del alias, como `comunidad.models.iniciales` («Lucía M.» → «LM»). */
fun inicialesAutor(alias: String): String =
    alias.split(" ").filter { it.isNotBlank() }.joinToString("") { it.take(1) }.uppercase()

/** El voto se ve al instante; si el servidor falla, se vuelve atrás. */
fun conVotoAlternado(publicacion: Publicacion) = publicacion.copy(
    votada = !publicacion.votada,
    cantidadVotos = (publicacion.cantidadVotos + if (publicacion.votada) -1 else 1).coerceAtLeast(0),
)

/** `#{{ tema|cut:" " }}`. */
fun etiquetaTema(tema: String) = "#" + tema.replace(" ", "")

/** Filtro del selector de institutos: sin importar mayúsculas ni tildes. */
fun filtrarInstitutos(institutos: List<InstitutoResena>, texto: String): List<InstitutoResena> {
    val buscado = sinTildes(texto.trim())
    if (buscado.isEmpty()) return institutos
    val palabras = buscado.split(Regex("\\s+"))
    return institutos.filter { instituto ->
        val nombre = sinTildes(instituto.nombre)
        palabras.all { it in nombre }
    }
}

private fun sinTildes(texto: String): String =
    Normalizer.normalize(texto.lowercase(), Normalizer.Form.NFD).replace(Regex("\\p{Mn}+"), "")

// Campos del formulario (los mismos nombres que la API).
const val CAMPO_TIPO = "tipo"
const val CAMPO_CATEGORIA = "categoria"
const val CAMPO_INSTITUTO = "instituto"
const val CAMPO_PUNTAJE = "puntaje"
const val CAMPO_TITULO = "titulo"
const val CAMPO_TEXTO = "texto"
const val CAMPO_RELACION = "relacion"
const val CAMPO_NORMAS = "normas"
const val CAMPO_GENERAL = "general"

private val CAMPOS_FORMULARIO = setOf(
    CAMPO_TIPO, CAMPO_CATEGORIA, CAMPO_INSTITUTO, CAMPO_PUNTAJE, CAMPO_TITULO, CAMPO_TEXTO, CAMPO_RELACION, CAMPO_NORMAS,
)

data class FormularioPublicacion(
    val tipo: String = Publicacion.TIPO_CONSULTA,
    val categoria: String = "",
    val instituto: InstitutoResena? = null,
    val puntaje: Int? = null,
    val titulo: String = "",
    val texto: String = "",
    /** El `<select>` de la web arranca en la primera opción. */
    val relacion: String = RELACION_INICIAL,
    val normas: Boolean = false,
) {
    val esResena: Boolean get() = tipo == Publicacion.TIPO_RESENA

    fun aEnviar() = NuevaPublicacion(
        tipo = tipo,
        categoria = if (esResena) "" else categoria,
        institutoId = if (esResena) instituto?.id else null,
        puntaje = if (esResena) puntaje else null,
        titulo = titulo.trim(),
        texto = texto.trim(),
        relacion = relacion,
        normas = normas,
    )

    companion object {
        const val RELACION_INICIAL = "aspirante"
    }
}

/**
 * Lo que valida la web antes de crear la publicación: primero el
 * formulario de Django (requeridos y largos) y después el servicio
 * (categoría, instituto y puntaje).
 */
fun validarPublicacion(formulario: FormularioPublicacion, minimo: Int = MINIMO_PUBLICACION): Map<String, String> {
    val errores = mutableMapOf<String, String>()
    val titulo = formulario.titulo.trim()
    val texto = formulario.texto.trim()
    when {
        titulo.isEmpty() -> errores[CAMPO_TITULO] = CAMPO_REQUERIDO
        titulo.length > LARGO_MAXIMO_TITULO ->
            errores[CAMPO_TITULO] =
                "Asegúrese de que este valor tenga como máximo $LARGO_MAXIMO_TITULO caracteres (tiene ${titulo.length})."
    }
    when {
        texto.isEmpty() -> errores[CAMPO_TEXTO] = CAMPO_REQUERIDO
        texto.length < minimo -> errores[CAMPO_TEXTO] = textoMuyCorto(minimo, texto.length)
    }
    if (formulario.relacion.isBlank()) errores[CAMPO_RELACION] = CAMPO_REQUERIDO
    if (!formulario.normas) errores[CAMPO_NORMAS] = CAMPO_REQUERIDO
    if (errores.isNotEmpty()) return errores
    if (formulario.esResena) {
        if (formulario.instituto == null) errores[CAMPO_INSTITUTO] = ELEGI_INSTITUTO
        if (formulario.puntaje !in 1..5) errores[CAMPO_PUNTAJE] = ELEGI_PUNTAJE
    } else if (formulario.categoria.isBlank()) {
        errores[CAMPO_CATEGORIA] = ELEGI_CATEGORIA
    }
    return errores
}

/** Lo que se está escribiendo en «Escribí una respuesta…» de una publicación. */
data class BorradorRespuesta(
    val texto: String = "",
    val relacion: String = FormularioPublicacion.RELACION_INICIAL,
)

data class ComunidadUiState(
    /** `null` mientras carga la primera vez. */
    val publicaciones: List<Publicacion>? = null,
    val cantidad: Int = 0,
    val pagina: Int = 1,
    val opciones: OpcionesComunidad? = null,
    /** Lo que está escrito en el buscador (se aplica al buscar). */
    val textoBuscador: String = "",
    val filtros: FiltrosComunidad = FiltrosComunidad(),
    val cargando: Boolean = true,
    val actualizando: Boolean = false,
    val error: Boolean = false,
    /** Publicaciones con las respuestas desplegadas (`<details>`). */
    val abiertas: Set<Int> = emptySet(),
    val borradores: Map<Int, BorradorRespuesta> = emptyMap(),
    /** Id de la publicación que se está votando, respondiendo o denunciando. */
    val ocupada: Int? = null,
    val formularioAbierto: Boolean = false,
    val formulario: FormularioPublicacion = FormularioPublicacion(),
    val errores: Map<String, String> = emptyMap(),
    val enviando: Boolean = false,
) {
    val paginas: Int get() = paginasDe(cantidad)
}

class ComunidadViewModel(
    private val comunidad: ComunidadRepository,
    authRepository: AuthRepository,
) : ViewModel() {

    private val _estado = MutableStateFlow(ComunidadUiState())
    val estado: StateFlow<ComunidadUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    private var trabajo: Job? = null
    private var sesionAnterior: Boolean? = null

    init {
        cargarOpciones()
        // Al iniciar o cerrar sesión cambia lo que se ve (lo propio en
        // moderación, los votos): se vuelve a pedir la página.
        viewModelScope.launch {
            authRepository.sesion.collect { sesion ->
                val ahora = sesion != null
                val antes = sesionAnterior
                sesionAnterior = ahora
                if (antes == null) {
                    pedir()
                } else if (antes != ahora) {
                    _estado.update { it.copy(formularioAbierto = false, borradores = emptyMap()) }
                    pedir()
                }
            }
        }
    }

    private fun cargarOpciones() {
        viewModelScope.launch {
            try {
                val opciones = comunidad.opciones()
                _estado.update { it.copy(opciones = opciones) }
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                // Se reintenta con "Reintentar" o al deslizar.
            }
        }
    }

    /** "Reintentar". */
    fun cargar() {
        _estado.update { it.copy(cargando = it.publicaciones == null, error = false) }
        if (_estado.value.opciones == null) cargarOpciones()
        pedir()
    }

    /** Deslizar para actualizar. */
    fun actualizar() {
        _estado.update { it.copy(actualizando = true) }
        if (_estado.value.opciones == null) cargarOpciones()
        pedir()
    }

    private fun pedir() {
        trabajo?.cancel()
        val actual = _estado.value
        trabajo = viewModelScope.launch {
            try {
                val pagina = comunidad.publicaciones(actual.filtros, actual.pagina)
                _estado.update {
                    it.copy(
                        publicaciones = pagina.results,
                        cantidad = pagina.count,
                        cargando = false,
                        actualizando = false,
                        error = false,
                    )
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                if (error.code() == 404 && actual.pagina > 1) {
                    // La página ya no existe (se borraron publicaciones): a la primera.
                    _estado.update { it.copy(pagina = 1) }
                    pedir()
                } else {
                    fallo(error)
                }
            } catch (error: Exception) {
                fallo(error)
            }
        }
    }

    private suspend fun fallo(error: Exception) {
        val hayDatos = _estado.value.publicaciones != null
        _estado.update { it.copy(cargando = false, actualizando = false, error = !hayDatos) }
        if (hayDatos) _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
    }

    // --- Filtros ---------------------------------------------------------

    fun cambiarBuscador(texto: String) = _estado.update { it.copy(textoBuscador = texto) }

    fun buscar() = aplicar { it.copy(texto = _estado.value.textoBuscador.trim()) }

    fun elegirCategoria(categoria: String) = aplicar { it.copy(categoria = categoria) }

    fun elegirOrden(orden: String) = aplicar { it.copy(orden = orden) }

    /** «Temas populares»: `?q=tema`, sin categoría ni orden (como el enlace de la web). */
    fun buscarTema(tema: String) {
        _estado.update { it.copy(textoBuscador = tema) }
        aplicar { FiltrosComunidad(texto = tema) }
    }

    private fun aplicar(cambio: (FiltrosComunidad) -> FiltrosComunidad) {
        _estado.update { it.copy(filtros = cambio(it.filtros), pagina = 1, cargando = true, abiertas = emptySet()) }
        pedir()
    }

    fun irAPagina(pagina: Int) {
        val estado = _estado.value
        if (pagina !in 1..estado.paginas || pagina == estado.pagina) return
        _estado.update { it.copy(pagina = pagina, cargando = true, abiertas = emptySet()) }
        pedir()
    }

    // --- Publicación -----------------------------------------------------

    fun alternarRespuestas(id: Int) = _estado.update {
        it.copy(abiertas = if (id in it.abiertas) it.abiertas - id else it.abiertas + id)
    }

    fun cambiarBorrador(id: Int, cambio: (BorradorRespuesta) -> BorradorRespuesta) = _estado.update {
        it.copy(borradores = it.borradores + (id to cambio(it.borradores[id] ?: BorradorRespuesta())))
    }

    private fun reemplazar(publicacion: Publicacion) = _estado.update { estado ->
        estado.copy(publicaciones = estado.publicaciones?.map { if (it.id == publicacion.id) publicacion else it })
    }

    fun votar(publicacion: Publicacion) {
        if (_estado.value.ocupada != null || !puedeInteractuar(publicacion)) return
        reemplazar(conVotoAlternado(publicacion))
        _estado.update { it.copy(ocupada = publicacion.id) }
        viewModelScope.launch {
            try {
                val voto = comunidad.votar(publicacion.id)
                reemplazar(publicacion.copy(votada = voto.votada, cantidadVotos = voto.cantidadVotos))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                reemplazar(publicacion)
                noDisponible(error)
            } finally {
                _estado.update { it.copy(ocupada = null) }
            }
        }
    }

    fun responder(publicacion: Publicacion) {
        if (_estado.value.ocupada != null) return
        val borrador = _estado.value.borradores[publicacion.id] ?: BorradorRespuesta()
        // `required minlength="5"` del campo y el mensaje del servicio.
        if (borrador.texto.trim().length < MINIMO_RESPUESTA) {
            viewModelScope.launch { _avisos.send(Aviso(ESCRIBI_RESPUESTA, TipoMensaje.Error)) }
            return
        }
        _estado.update { it.copy(ocupada = publicacion.id) }
        viewModelScope.launch {
            try {
                val enviada = comunidad.responder(publicacion.id, borrador.texto, borrador.relacion)
                reemplazar(enviada.publicacion)
                _estado.update { it.copy(borradores = it.borradores - publicacion.id) }
                _avisos.send(Aviso(enviada.mensaje, TipoMensaje.Exito))
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                if (error.code() == 400) {
                    val mensaje = error.erroresDeCampo().values.joinToString(" ").ifBlank { ESCRIBI_RESPUESTA }
                    _avisos.send(Aviso(mensaje, TipoMensaje.Error))
                } else {
                    noDisponible(error)
                }
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(ocupada = null) }
            }
        }
    }

    /** Foto de perfil de un autor; null si no tiene o no se pudo bajar. */
    suspend fun fotoAutor(url: String): Bitmap? = comunidad.fotoAutor(url)

    /** Con uno de `MOTIVOS_DENUNCIA`, elegido en el diálogo, como la web. */
    fun denunciar(publicacion: Publicacion, motivo: String) {
        if (_estado.value.ocupada != null) return
        _estado.update { it.copy(ocupada = publicacion.id) }
        viewModelScope.launch {
            try {
                val denuncia = comunidad.denunciar(publicacion.id, motivo)
                // `messages.info`: se ve con el tilde verde, como los demás avisos.
                _avisos.send(Aviso(denuncia.mensaje, TipoMensaje.Exito))
                // Puede haber quedado oculta (3 denuncias): se recarga la página.
                if (denuncia.nueva) pedir()
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                noDisponible(error)
            } finally {
                _estado.update { it.copy(ocupada = null) }
            }
        }
    }

    /** 404: ya no está publicada (moderada u oculta): se recarga la lista. */
    private suspend fun noDisponible(error: Exception) {
        if (error is HttpException && error.code() == 404) {
            _avisos.send(Aviso(PUBLICACION_NO_DISPONIBLE, TipoMensaje.Error))
            pedir()
        } else {
            _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
        }
    }

    // --- Crear consulta / reseña -------------------------------------------

    fun abrirFormulario() = _estado.update { it.copy(formularioAbierto = true) }

    /** Al cerrar sin enviar se conserva lo escrito, como el `<dialog>`. */
    fun cerrarFormulario() = _estado.update { it.copy(formularioAbierto = false) }

    fun cambiarFormulario(cambio: (FormularioPublicacion) -> FormularioPublicacion) = _estado.update { estado ->
        val nuevo = cambio(estado.formulario)
        val anterior = estado.formulario
        val corregidos = buildSet {
            if (nuevo.tipo != anterior.tipo) add(CAMPO_TIPO)
            if (nuevo.categoria != anterior.categoria) add(CAMPO_CATEGORIA)
            if (nuevo.instituto != anterior.instituto) add(CAMPO_INSTITUTO)
            if (nuevo.puntaje != anterior.puntaje) add(CAMPO_PUNTAJE)
            if (nuevo.titulo != anterior.titulo) add(CAMPO_TITULO)
            if (nuevo.texto != anterior.texto) add(CAMPO_TEXTO)
            if (nuevo.relacion != anterior.relacion) add(CAMPO_RELACION)
            if (nuevo.normas != anterior.normas) add(CAMPO_NORMAS)
        }
        estado.copy(formulario = nuevo, errores = estado.errores - corregidos - CAMPO_GENERAL)
    }

    fun publicar() {
        val estado = _estado.value
        if (estado.enviando) return
        val errores = validarPublicacion(estado.formulario, estado.opciones?.minimoCaracteres ?: MINIMO_PUBLICACION)
        if (errores.isNotEmpty()) {
            _estado.update { it.copy(errores = errores) }
            return
        }
        _estado.update { it.copy(enviando = true, errores = emptyMap()) }
        viewModelScope.launch {
            try {
                val enviada = comunidad.publicar(estado.formulario.aEnviar())
                // Como el redirect de la web a `web:comunidad`: sin filtros, página 1.
                _estado.update {
                    it.copy(
                        formularioAbierto = false,
                        formulario = FormularioPublicacion(),
                        filtros = FiltrosComunidad(),
                        textoBuscador = "",
                        pagina = 1,
                        abiertas = emptySet(),
                    )
                }
                _avisos.send(Aviso(enviada.mensaje, TipoMensaje.Exito))
                pedir()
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
                    _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
                }
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(enviando = false) }
            }
        }
    }

    companion object {
        /** El `Http404("Publicación no disponible.")` de la web. */
        const val PUBLICACION_NO_DISPONIBLE = "Publicación no disponible."

        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                ComunidadViewModel(app.contenedor.comunidadRepository, app.contenedor.authRepository)
            }
        }
    }
}
