package ar.com.estuguia.ui.screens.comunidad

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
import ar.com.estuguia.data.model.AdjuntoPublicacion
import ar.com.estuguia.data.model.CarreraConsulta
import ar.com.estuguia.data.model.EdicionPublicacion
import ar.com.estuguia.data.model.InstitutoResena
import ar.com.estuguia.data.model.NuevaPublicacion
import ar.com.estuguia.data.model.OpcionesComunidad
import ar.com.estuguia.data.model.Publicacion
import ar.com.estuguia.data.model.RespuestaComunidad
import ar.com.estuguia.data.repository.AdjuntoNuevo
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.data.repository.ComunidadRepository
import ar.com.estuguia.data.repository.FiltrosComunidad
import ar.com.estuguia.data.repository.PerfilRepository
import ar.com.estuguia.data.repository.TAMANIO_MAXIMO_ADJUNTO
import ar.com.estuguia.data.repository.errorAdjunto
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.screens.fichas.Aviso
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.stateIn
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

/** «Denunciar»: publicada y que no sea propia. */
fun puedeDenunciar(publicacion: Publicacion) =
    publicacion.publicada && !publicacion.esPropia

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

// --- Menú «···» (`menu_publicacion.html` y `menu_respuesta.html`) ------

enum class OpcionMenu(val etiqueta: String) {
    Guardar("Guardar"),
    QuitarGuardada("Quitar de guardadas"),
    Editar("Editar"),
    Eliminar("Eliminar"),
    Denunciar("Denunciar"),

    /** Se ve apagada, sin acción. */
    YaDenunciada("Ya la denunciaste"),
}

/** Las opciones del menú de una publicación, en el orden del sitio. */
fun opcionesPublicacion(publicacion: Publicacion): List<OpcionMenu> = buildList {
    add(if (publicacion.guardada) OpcionMenu.QuitarGuardada else OpcionMenu.Guardar)
    when {
        publicacion.esPropia -> addAll(listOf(OpcionMenu.Editar, OpcionMenu.Eliminar))
        publicacion.yaDenunciada -> add(OpcionMenu.YaDenunciada)
        publicacion.publicada -> add(OpcionMenu.Denunciar)
    }
}

/** Las opciones del menú de una respuesta. */
fun opcionesRespuesta(respuesta: RespuestaComunidad): List<OpcionMenu> = when {
    respuesta.esPropia -> listOf(OpcionMenu.Editar, OpcionMenu.Eliminar)
    respuesta.yaDenunciada -> listOf(OpcionMenu.YaDenunciada)
    else -> listOf(OpcionMenu.Denunciar)
}

/** Aviso al guardar o quitar (el sitio vuelve a la lista sin mensaje). */
fun textoGuardada(guardada: Boolean) =
    if (guardada) "Guardaste la publicación. La encontrás en «Guardadas»." else "La quitaste de tus guardadas."

const val PUBLICACION_ELIMINADA = "Publicación eliminada."

/**
 * Avisos cortos al publicar: reemplazan el `mensaje` del servidor
 * (más largo), que queda solo para el sitio.
 */
const val PUBLICACION_CREADA = "Publicación creada"
const val RESPUESTA_PUBLICADA = "Respuesta publicada"

/** `apps.comunidad.services.eliminar_respuesta_propia`. */
const val RESPUESTA_ELIMINADA = "Respuesta eliminada."
const val FALTA_MOTIVO = "Elegí un motivo para denunciar."
const val LARGO_MAXIMO_DETALLE = 150

/** Lo que se denuncia: una publicación o una de sus respuestas. */
data class DenunciaEnCurso(
    val publicacionId: Int,
    val respuestaId: Int? = null,
    /** «Denunciar publicación» o «Denunciar respuesta». */
    val encabezado: String,
    /** «¿Qué problema tiene X?»: «Título» o «la respuesta de Lucía M.». */
    val denunciado: String,
    val enviando: Boolean = false,
)

fun denunciaDe(publicacion: Publicacion) = DenunciaEnCurso(
    publicacionId = publicacion.id,
    encabezado = "Denunciar publicación",
    denunciado = "«${publicacion.titulo}»",
)

fun denunciaDe(publicacion: Publicacion, respuesta: RespuestaComunidad) = DenunciaEnCurso(
    publicacionId = publicacion.id,
    respuestaId = respuesta.id,
    encabezado = "Denunciar respuesta",
    denunciado = "la respuesta de ${respuesta.autor}",
)

/** «Eliminar» siempre pide confirmación (`data-confirmar`). */
sealed class Confirmacion(val titulo: String, val texto: String) {
    class EliminarPublicacion(val id: Int, tituloPublicacion: String) : Confirmacion(
        "¿Eliminar publicación?",
        "¿Eliminar «$tituloPublicacion»? También se borran sus respuestas y votos. No se puede deshacer.",
    )

    class EliminarRespuesta(val publicacionId: Int, val id: Int) : Confirmacion(
        "¿Eliminar tu respuesta?",
        "Se borra de la publicación. No se puede deshacer.",
    )
}

/** «Editar respuesta» (`dialogo_editar_respuesta.html`). */
data class EdicionRespuestaEnCurso(
    val id: Int,
    val texto: String,
    val error: String? = null,
    val enviando: Boolean = false,
)

/** «Editar consulta / reseña» (`comunidad_editar.html`). */
data class EdicionPublicacionEnCurso(
    val id: Int,
    val esResena: Boolean,
    val categoria: String,
    val titulo: String,
    val texto: String,
    val adjuntoActual: AdjuntoPublicacion?,
    val quitarAdjunto: Boolean = false,
    val adjuntoNuevo: AdjuntoNuevo? = null,
    val errores: Map<String, String> = emptyMap(),
    val enviando: Boolean = false,
) {
    fun aEnviar() = EdicionPublicacion(
        titulo = titulo.trim(),
        texto = texto.trim(),
        categoria = if (esResena) "" else categoria,
        // Un archivo nuevo ya reemplaza al actual.
        quitarAdjunto = quitarAdjunto && adjuntoNuevo == null,
    )

    companion object {
        fun de(publicacion: Publicacion) = EdicionPublicacionEnCurso(
            id = publicacion.id,
            esResena = publicacion.esResena,
            categoria = publicacion.categoria,
            titulo = publicacion.titulo,
            texto = publicacion.texto,
            adjuntoActual = publicacion.adjunto,
        )
    }
}

/** «Editar consulta» o «Editar reseña». */
fun tituloEdicion(esResena: Boolean) = if (esResena) "Editar reseña" else "Editar consulta"

/** Lo que valida el formulario de edición antes de enviar. */
fun validarEdicion(edicion: EdicionPublicacionEnCurso, minimo: Int = MINIMO_PUBLICACION): Map<String, String> {
    val errores = mutableMapOf<String, String>()
    errorTitulo(edicion.titulo)?.let { errores[CAMPO_TITULO] = it }
    errorTexto(edicion.texto, minimo)?.let { errores[CAMPO_TEXTO] = it }
    if (errores.isEmpty() && !edicion.esResena && edicion.categoria.isBlank()) errores[CAMPO_CATEGORIA] = ELEGI_CATEGORIA
    return errores
}

private fun errorTitulo(titulo: String): String? {
    val limpio = titulo.trim()
    return when {
        limpio.isEmpty() -> CAMPO_REQUERIDO
        limpio.length > LARGO_MAXIMO_TITULO ->
            "Asegúrese de que este valor tenga como máximo $LARGO_MAXIMO_TITULO caracteres (tiene ${limpio.length})."
        else -> null
    }
}

private fun errorTexto(texto: String, minimo: Int): String? {
    val limpio = texto.trim()
    return when {
        limpio.isEmpty() -> CAMPO_REQUERIDO
        limpio.length < minimo -> textoMuyCorto(minimo, limpio.length)
        else -> null
    }
}

// --- Instituto y carrera de la consulta (`comunidad.js`) ---------------

/** Reseña: cualquier instituto reseñable. Consulta: los que tienen carreras publicadas. */
fun institutosPara(tipo: String, opciones: OpcionesComunidad?): List<InstitutoResena> = when {
    opciones == null -> emptyList()
    tipo == Publicacion.TIPO_RESENA -> opciones.institutos
    else -> opciones.institutosConsulta
}

/** La carrera se elige después del instituto, entre las suyas. */
fun carrerasDe(instituto: InstitutoResena?, opciones: OpcionesComunidad?): List<CarreraConsulta> =
    if (instituto == null) emptyList() else opciones?.carrerasConsulta.orEmpty().filter { it.institutoId == instituto.id }

/** Al cambiar el tipo se conserva el instituto si sigue entre los ofrecidos. */
fun conTipo(formulario: FormularioPublicacion, tipo: String, opciones: OpcionesComunidad?): FormularioPublicacion {
    val instituto = formulario.instituto?.takeIf { elegido -> institutosPara(tipo, opciones).any { it.id == elegido.id } }
    val carrera = if (tipo == Publicacion.TIPO_RESENA) null else formulario.carrera?.takeIf { it.institutoId == instituto?.id }
    return formulario.copy(tipo = tipo, instituto = instituto, carrera = carrera)
}

/** Otro instituto: la carrera elegida solo queda si es de ese instituto. */
fun conInstituto(formulario: FormularioPublicacion, instituto: InstitutoResena?): FormularioPublicacion =
    formulario.copy(instituto = instituto, carrera = formulario.carrera?.takeIf { it.institutoId == instituto?.id })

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
const val CAMPO_CARRERA = "carrera"
const val CAMPO_ADJUNTO = "adjunto"
const val CAMPO_GENERAL = "general"

private val CAMPOS_FORMULARIO = setOf(
    CAMPO_TIPO, CAMPO_CATEGORIA, CAMPO_INSTITUTO, CAMPO_CARRERA, CAMPO_PUNTAJE, CAMPO_TITULO, CAMPO_TEXTO,
    CAMPO_RELACION, CAMPO_NORMAS, CAMPO_ADJUNTO,
)

private val CAMPOS_EDICION = setOf(CAMPO_CATEGORIA, CAMPO_TITULO, CAMPO_TEXTO, CAMPO_ADJUNTO)

/** Errores de un 400: los de [campos] por campo y el resto juntos en [CAMPO_GENERAL]. */
private fun repartirErrores(porCampo: Map<String, String>, campos: Set<String>): Map<String, String> {
    val generales = porCampo.filterKeys { it !in campos }.values.joinToString(" ")
    return porCampo.filterKeys { it in campos } +
        (if (generales.isNotBlank()) mapOf(CAMPO_GENERAL to generales) else emptyMap())
}

data class FormularioPublicacion(
    val tipo: String = Publicacion.TIPO_CONSULTA,
    val categoria: String = "",
    /** Reseña: el reseñado (obligatorio). Consulta: opcional («Ninguno / General»). */
    val instituto: InstitutoResena? = null,
    /** Solo consultas, opcional, entre las del instituto elegido. */
    val carrera: CarreraConsulta? = null,
    val puntaje: Int? = null,
    val titulo: String = "",
    val texto: String = "",
    /** El `<select>` de la web arranca en la primera opción. */
    val relacion: String = RELACION_INICIAL,
    val normas: Boolean = false,
    /** «Adjuntar resumen o imagen» (opcional). */
    val adjunto: AdjuntoNuevo? = null,
) {
    val esResena: Boolean get() = tipo == Publicacion.TIPO_RESENA

    fun aEnviar() = NuevaPublicacion(
        tipo = tipo,
        categoria = if (esResena) "" else categoria,
        institutoId = instituto?.id,
        carreraId = if (esResena) null else carrera?.id,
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
    errorTitulo(formulario.titulo)?.let { errores[CAMPO_TITULO] = it }
    errorTexto(formulario.texto, minimo)?.let { errores[CAMPO_TEXTO] = it }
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
    val denuncia: DenunciaEnCurso? = null,
    val confirmacion: Confirmacion? = null,
    val edicion: EdicionPublicacionEnCurso? = null,
    val edicionRespuesta: EdicionRespuestaEnCurso? = null,
    /** Id del adjunto (PDF) que se está bajando para abrir. */
    val abriendoAdjunto: Int? = null,
) {
    /** Se está viendo una sola publicación (abierta desde una notificación). */
    val enPublicacionSola: Boolean get() = filtros.publicacion != null

    val paginas: Int get() = paginasDe(cantidad)

    /** El chip «Guardadas» está elegido. */
    val enGuardadas: Boolean
        get() = filtros.categoria.isNotEmpty() && filtros.categoria == (opciones?.filtroGuardadas ?: FILTRO_GUARDADAS)

    /** Motivos de `comunidad/opciones/`, o los del sitio hasta que lleguen. */
    val motivosDenuncia: List<String>
        get() = opciones?.motivosDenuncia?.takeIf { it.isNotEmpty() } ?: MOTIVOS_DENUNCIA

    val minimoTexto: Int get() = opciones?.minimoCaracteres ?: MINIMO_PUBLICACION
}

/** Valor de `categoria` de «Guardadas» hasta que llegan las opciones. */
const val FILTRO_GUARDADAS = "guardadas"

/**
 * Filtros que corresponden al escribir en el buscador, o null si no cambian.
 * Escribir no busca (eso pasa al tocar «Buscar»), pero dejar el campo vacío
 * con una búsqueda aplicada la quita, como `comunidad.js` en la web: vuelven
 * todas las publicaciones con la categoría y el orden elegidos.
 */
fun filtrosAlEscribir(texto: String, filtros: FiltrosComunidad): FiltrosComunidad? =
    if (texto.isBlank() && filtros.texto.isNotEmpty()) filtros.copy(texto = "") else null

class ComunidadViewModel(
    private val comunidad: ComunidadRepository,
    authRepository: AuthRepository,
    private val archivos: Archivos,
    private val perfil: PerfilRepository,
) : ViewModel() {

    private val _estado = MutableStateFlow(ComunidadUiState())
    val estado: StateFlow<ComunidadUiState> = _estado.asStateFlow()

    /** Punto rojo de la campana: el mismo número que la pestaña «Comunidad». */
    val sinLeer: StateFlow<Int> = perfil.resumen
        .map { it?.comunidadSinLeer ?: 0 }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), 0)

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    /** PDF adjunto ya bajado: la pantalla lo abre con la app del teléfono. */
    private val _pdfs = Channel<Uri>(Channel.BUFFERED)
    val pdfs: Flow<Uri> = _pdfs.receiveAsFlow()

    private var trabajo: Job? = null
    private var sesionAnterior: Boolean? = null

    init {
        cargarOpciones()
        // Notificación tocada en «Mis consultas»: se abre esa publicación.
        viewModelScope.launch {
            comunidad.publicacionPorAbrir.filterNotNull().collect { publicacion ->
                comunidad.publicacionAbierta()
                verPublicacion(publicacion)
            }
        }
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
                    _estado.update {
                        it.copy(
                            formularioAbierto = false,
                            borradores = emptyMap(),
                            denuncia = null,
                            confirmacion = null,
                            edicion = null,
                            edicionRespuesta = null,
                            // «Guardadas» pide sesión: al salir se vuelve a «Todas».
                            filtros = if (!ahora && it.enGuardadas) it.filtros.copy(categoria = "") else it.filtros,
                            pagina = if (!ahora && it.enGuardadas) 1 else it.pagina,
                        )
                    }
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

    /** Deslizar para actualizar (también el punto rojo de la campana). */
    fun actualizar() {
        _estado.update { it.copy(actualizando = true) }
        if (_estado.value.opciones == null) cargarOpciones()
        pedir()
        viewModelScope.launch { perfil.actualizar() }
    }

    private fun pedir() {
        trabajo?.cancel()
        val actual = _estado.value
        trabajo = viewModelScope.launch {
            try {
                val pagina = comunidad.publicaciones(actual.filtros, actual.pagina)
                // Una respuesta vieja (ya se pidió otra búsqueda) no pisa la lista.
                ensureActive()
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

    fun cambiarBuscador(texto: String) {
        _estado.update { it.copy(textoBuscador = texto) }
        filtrosAlEscribir(texto, _estado.value.filtros)?.let { nuevos -> aplicar { nuevos } }
    }

    /** La × del buscador. */
    fun limpiarBuscador() = cambiarBuscador("")

    fun buscar() = aplicar { it.copy(texto = _estado.value.textoBuscador.trim(), publicacion = null) }

    fun elegirCategoria(categoria: String) = aplicar { it.copy(categoria = categoria, publicacion = null) }

    fun elegirOrden(orden: String) = aplicar { it.copy(orden = orden, publicacion = null) }

    // --- Notificaciones --------------------------------------------------

    /** Solo [publicacion], con sus respuestas: la de una notificación tocada en «Mis consultas». */
    fun verPublicacion(publicacion: Int) {
        _estado.update {
            it.copy(
                textoBuscador = "",
                filtros = FiltrosComunidad(publicacion = publicacion),
                pagina = 1,
                cargando = true,
                abiertas = setOf(publicacion),
            )
        }
        pedir()
    }

    /** «Ver todas las publicaciones»: sale de la publicación abierta. */
    fun verTodas() = aplicar { FiltrosComunidad(orden = it.orden) }

    /** Chip de carrera o instituto de una publicación: `?q=nombre&orden=…`, como el sitio. */
    fun buscarVinculo(nombre: String) {
        _estado.update { it.copy(textoBuscador = nombre) }
        aplicar { FiltrosComunidad(texto = nombre, orden = it.orden) }
    }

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
                _avisos.send(Aviso(RESPUESTA_PUBLICADA, TipoMensaje.Exito))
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

    // --- Denunciar (publicación o respuesta) ------------------------------

    fun abrirDenuncia(denuncia: DenunciaEnCurso) = _estado.update { it.copy(denuncia = denuncia) }

    fun cerrarDenuncia() = _estado.update { if (it.denuncia?.enviando == true) it else it.copy(denuncia = null) }

    /** Con uno de `motivos_denuncia` y el detalle opcional, como el diálogo del sitio. */
    fun enviarDenuncia(motivo: String?, detalle: String) {
        val denuncia = _estado.value.denuncia ?: return
        if (denuncia.enviando) return
        if (motivo.isNullOrBlank()) {
            viewModelScope.launch { _avisos.send(Aviso(FALTA_MOTIVO, TipoMensaje.Error)) }
            return
        }
        _estado.update { it.copy(denuncia = denuncia.copy(enviando = true)) }
        viewModelScope.launch {
            try {
                val respuesta = if (denuncia.respuestaId == null) {
                    comunidad.denunciar(denuncia.publicacionId, motivo, detalle.take(LARGO_MAXIMO_DETALLE))
                } else {
                    comunidad.denunciarRespuesta(denuncia.respuestaId, motivo, detalle.take(LARGO_MAXIMO_DETALLE))
                }
                _estado.update { it.copy(denuncia = null) }
                // `messages.info`: se ve con el tilde verde, como los demás avisos.
                _avisos.send(Aviso(respuesta.mensaje, TipoMensaje.Exito))
                // Marca «Ya la denunciaste» y, con 3 denuncias, puede haber quedado oculta.
                pedir()
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                _estado.update { it.copy(denuncia = null) }
                if (error.code() == 400) {
                    val mensaje = error.erroresDeCampo().values.joinToString(" ").ifBlank { FALTA_MOTIVO }
                    _avisos.send(Aviso(mensaje, TipoMensaje.Error))
                } else {
                    noDisponible(error)
                }
            } catch (error: Exception) {
                _estado.update { it.copy(denuncia = it.denuncia?.copy(enviando = false)) }
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
        }
    }

    // --- Guardadas ---------------------------------------------------------

    fun alternarGuardada(publicacion: Publicacion) {
        if (_estado.value.ocupada != null) return
        _estado.update { it.copy(ocupada = publicacion.id) }
        viewModelScope.launch {
            try {
                val guardada = comunidad.alternarGuardada(publicacion.id)
                reemplazar(publicacion.copy(guardada = guardada))
                _avisos.send(Aviso(textoGuardada(guardada), TipoMensaje.Exito))
                // En «Guardadas», la que se quita deja de estar en la lista.
                if (!guardada && _estado.value.enGuardadas) pedir()
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                noDisponible(error)
            } finally {
                _estado.update { it.copy(ocupada = null) }
            }
        }
    }

    // --- Eliminar (siempre con confirmación) --------------------------------

    fun pedirConfirmacion(confirmacion: Confirmacion) = _estado.update { it.copy(confirmacion = confirmacion) }

    fun cancelarConfirmacion() = _estado.update { it.copy(confirmacion = null) }

    fun confirmar() {
        val confirmacion = _estado.value.confirmacion ?: return
        _estado.update { it.copy(confirmacion = null) }
        when (confirmacion) {
            is Confirmacion.EliminarPublicacion -> eliminar(confirmacion.id, PUBLICACION_ELIMINADA) {
                comunidad.eliminarPublicacion(confirmacion.id)
            }
            is Confirmacion.EliminarRespuesta -> eliminar(confirmacion.publicacionId, RESPUESTA_ELIMINADA) {
                comunidad.eliminarRespuesta(confirmacion.id)
            }
        }
    }

    private fun eliminar(publicacionId: Int, mensaje: String, accion: suspend () -> Unit) {
        if (_estado.value.ocupada != null) return
        _estado.update { it.copy(ocupada = publicacionId) }
        viewModelScope.launch {
            try {
                accion()
                _avisos.send(Aviso(mensaje, TipoMensaje.Exito))
                pedir()
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                noDisponible(error)
            } finally {
                _estado.update { it.copy(ocupada = null) }
            }
        }
    }

    // --- Editar respuesta ----------------------------------------------------

    fun abrirEdicionRespuesta(respuesta: RespuestaComunidad) =
        _estado.update { it.copy(edicionRespuesta = EdicionRespuestaEnCurso(respuesta.id, respuesta.texto)) }

    fun cambiarEdicionRespuesta(texto: String) =
        _estado.update { it.copy(edicionRespuesta = it.edicionRespuesta?.copy(texto = texto, error = null)) }

    fun cerrarEdicionRespuesta() =
        _estado.update { if (it.edicionRespuesta?.enviando == true) it else it.copy(edicionRespuesta = null) }

    fun guardarEdicionRespuesta() {
        val edicion = _estado.value.edicionRespuesta ?: return
        if (edicion.enviando) return
        // `required minlength="5"` del diálogo.
        if (edicion.texto.trim().length < MINIMO_RESPUESTA) {
            _estado.update { it.copy(edicionRespuesta = edicion.copy(error = ESCRIBI_RESPUESTA)) }
            return
        }
        _estado.update { it.copy(edicionRespuesta = edicion.copy(enviando = true)) }
        viewModelScope.launch {
            try {
                val editada = comunidad.editarRespuesta(edicion.id, edicion.texto)
                reemplazar(editada.publicacion)
                _estado.update { it.copy(edicionRespuesta = null) }
                _avisos.send(Aviso(editada.mensaje, TipoMensaje.Exito))
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                if (error.code() == 400) {
                    val mensaje = error.erroresDeCampo().values.joinToString(" ").ifBlank { ESCRIBI_RESPUESTA }
                    _estado.update { it.copy(edicionRespuesta = it.edicionRespuesta?.copy(error = mensaje, enviando = false)) }
                } else {
                    _estado.update { it.copy(edicionRespuesta = null) }
                    noDisponible(error)
                }
            } catch (error: Exception) {
                _estado.update { it.copy(edicionRespuesta = it.edicionRespuesta?.copy(enviando = false)) }
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
        }
    }

    // --- Editar publicación --------------------------------------------------

    fun abrirEdicion(publicacion: Publicacion) =
        _estado.update { it.copy(edicion = EdicionPublicacionEnCurso.de(publicacion)) }

    fun cerrarEdicion() = _estado.update { if (it.edicion?.enviando == true) it else it.copy(edicion = null) }

    fun cambiarEdicion(cambio: (EdicionPublicacionEnCurso) -> EdicionPublicacionEnCurso) = _estado.update { estado ->
        val anterior = estado.edicion ?: return@update estado
        val nueva = cambio(anterior)
        val corregidos = buildSet {
            if (nueva.categoria != anterior.categoria) add(CAMPO_CATEGORIA)
            if (nueva.titulo != anterior.titulo) add(CAMPO_TITULO)
            if (nueva.texto != anterior.texto) add(CAMPO_TEXTO)
            if (nueva.adjuntoNuevo != anterior.adjuntoNuevo || nueva.quitarAdjunto != anterior.quitarAdjunto) {
                add(CAMPO_ADJUNTO)
            }
        }
        estado.copy(edicion = nueva.copy(errores = nueva.errores - corregidos - CAMPO_GENERAL))
    }

    fun guardarEdicion() {
        val estado = _estado.value
        val edicion = estado.edicion ?: return
        if (edicion.enviando) return
        val errores = validarEdicion(edicion, estado.minimoTexto)
        if (errores.isNotEmpty()) {
            _estado.update { it.copy(edicion = edicion.copy(errores = errores)) }
            return
        }
        _estado.update { it.copy(edicion = edicion.copy(enviando = true, errores = emptyMap())) }
        viewModelScope.launch {
            try {
                val editada = comunidad.editarPublicacion(edicion.id, edicion.aEnviar(), edicion.adjuntoNuevo)
                reemplazar(editada.publicacion)
                _estado.update { it.copy(edicion = null) }
                _avisos.send(Aviso(editada.mensaje, TipoMensaje.Exito))
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                if (error.code() == 400) {
                    val errores = repartirErrores(error.erroresDeCampo(), CAMPOS_EDICION)
                    _estado.update { it.copy(edicion = it.edicion?.copy(errores = errores, enviando = false)) }
                } else {
                    _estado.update { it.copy(edicion = null) }
                    noDisponible(error)
                }
            } catch (error: Exception) {
                _estado.update { it.copy(edicion = it.edicion?.copy(enviando = false)) }
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            }
        }
    }

    // --- Adjuntos ------------------------------------------------------------

    /** El archivo elegido para el formulario de publicar. */
    fun elegirAdjunto(uri: Uri?) = leerAdjunto(uri) { adjunto, error ->
        _estado.update {
            it.copy(
                formulario = if (adjunto != null) it.formulario.copy(adjunto = adjunto) else it.formulario,
                errores = if (error != null) it.errores + (CAMPO_ADJUNTO to error) else it.errores - CAMPO_ADJUNTO,
            )
        }
    }

    fun quitarAdjuntoElegido() = cambiarFormulario { it.copy(adjunto = null) }

    /** El archivo elegido para reemplazar el actual al editar. */
    fun elegirAdjuntoEdicion(uri: Uri?) = leerAdjunto(uri) { adjunto, error ->
        if (adjunto != null) cambiarEdicion { it.copy(adjuntoNuevo = adjunto, quitarAdjunto = false) }
        if (error != null) {
            _estado.update { estado ->
                estado.copy(edicion = estado.edicion?.let { it.copy(errores = it.errores + (CAMPO_ADJUNTO to error)) })
            }
        }
    }

    private fun leerAdjunto(uri: Uri?, alTerminar: (AdjuntoNuevo?, String?) -> Unit) {
        if (uri == null) return
        viewModelScope.launch {
            val archivo = archivos.leer(uri, TAMANIO_MAXIMO_ADJUNTO)
            when {
                archivo == null -> alTerminar(null, "No pudimos leer el archivo. Probá con otro.")
                else -> {
                    val tamanio = if (archivo.excedido) TAMANIO_MAXIMO_ADJUNTO + 1 else archivo.bytes.size
                    val error = errorAdjunto(archivo.nombre, archivo.tipo, tamanio)
                    if (error != null) {
                        alTerminar(null, error)
                    } else {
                        alTerminar(AdjuntoNuevo(archivo.nombre, archivo.tipo, archivo.bytes), null)
                    }
                }
            }
        }
    }

    /** La imagen adjunta para mostrar en la tarjeta; null si no se pudo bajar. */
    suspend fun imagenAdjunta(url: String): Bitmap? = comunidad.imagenAdjunta(url)

    /** Baja el PDF y lo pasa a la pantalla para abrirlo con la app del teléfono. */
    fun abrirPdf(adjunto: AdjuntoPublicacion) {
        if (_estado.value.abriendoAdjunto != null) return
        _estado.update { it.copy(abriendoAdjunto = adjunto.id) }
        viewModelScope.launch {
            try {
                val bytes = comunidad.archivoAdjunto(adjunto.url)
                val uri = archivos.compartible("adjuntos", adjunto.nombre.ifBlank { "adjunto.pdf" }, bytes)
                if (uri == null) {
                    _avisos.send(Aviso("No pudimos abrir el archivo. Probá de nuevo.", TipoMensaje.Error))
                } else {
                    _pdfs.send(uri)
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(abriendoAdjunto = null) }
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
            if (nuevo.carrera != anterior.carrera) add(CAMPO_CARRERA)
            if (nuevo.adjunto != anterior.adjunto) add(CAMPO_ADJUNTO)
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
        val errores = validarPublicacion(estado.formulario, estado.minimoTexto)
        if (errores.isNotEmpty()) {
            _estado.update { it.copy(errores = errores) }
            return
        }
        _estado.update { it.copy(enviando = true, errores = emptyMap()) }
        viewModelScope.launch {
            try {
                val enviada = comunidad.publicar(estado.formulario.aEnviar(), estado.formulario.adjunto)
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
                _avisos.send(Aviso(PUBLICACION_CREADA, TipoMensaje.Exito))
                pedir()
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                if (error.code() == 400) {
                    val errores = repartirErrores(error.erroresDeCampo(), CAMPOS_FORMULARIO)
                    _estado.update { it.copy(errores = errores) }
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
                ComunidadViewModel(
                    app.contenedor.comunidadRepository,
                    app.contenedor.authRepository,
                    app.contenedor.archivos,
                    app.contenedor.perfilRepository,
                )
            }
        }
    }
}
