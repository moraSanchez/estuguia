package ar.com.estuguia.ui.screens.admin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.toRoute
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.cuerpoDeError
import ar.com.estuguia.data.api.mensajeHttp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.api.parsearErroresDeCampo
import ar.com.estuguia.data.api.parsearErroresDeFilas
import ar.com.estuguia.data.model.BorradoPrevisto
import ar.com.estuguia.data.model.ConvenioEditor
import ar.com.estuguia.data.model.InstitutoEditor
import ar.com.estuguia.data.model.MensajePanel
import ar.com.estuguia.data.model.Opcion
import ar.com.estuguia.data.model.OpcionId
import ar.com.estuguia.data.repository.AdminRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.navigation.RutaEditorConvenio
import ar.com.estuguia.ui.navigation.RutaEditorInstituto
import ar.com.estuguia.ui.screens.fichas.Aviso
import kotlinx.coroutines.CancellationException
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
import kotlinx.serialization.json.JsonObject
import retrofit2.HttpException

/** Un instituto o un convenio, listo para el editor. Nuevo si no trae ninguno. */
data class Registro(
    val titulo: String,
    val formulario: FormularioRegistro,
    val puedeEditar: Boolean,
    val puedeBorrar: Boolean,
    val instituto: InstitutoEditor? = null,
    val convenio: ConvenioEditor? = null,
)

data class OpcionesRegistro(
    /** Por nombre de campo. */
    val listas: Map<String, List<Pair<String, String>>>,
    val localidades: List<Pair<Int?, String>> = emptyList(),
)

/** Lo que cambia entre editar un instituto y un convenio. */
interface OrigenRegistro {
    fun nuevo(): Registro
    suspend fun opciones(): OpcionesRegistro
    suspend fun traer(id: Int): Registro

    /** Sin [id], lo agrega. Devuelve el mensaje y lo guardado. */
    suspend fun guardar(id: Int?, cambios: JsonObject): Pair<String, Registro>
    suspend fun borradoPrevisto(id: Int): BorradoPrevisto
    suspend fun borrar(id: Int): MensajePanel
}

private fun conVacia(texto: String, opciones: List<Opcion>) =
    listOf("" to texto) + opciones.map { it.valor to it.etiqueta }

private fun porId(texto: String, opciones: List<OpcionId>) =
    listOf("" to texto) + opciones.map { it.id.toString() to it.etiqueta }

class OrigenInstitutos(private val admin: AdminRepository) : OrigenRegistro {
    override fun nuevo() = Registro(
        "Nuevo instituto", FormularioRegistro.de(null as InstitutoEditor?), puedeEditar = true, puedeBorrar = false,
    )

    override suspend fun opciones() = admin.opcionesInstituto().let { opciones ->
        OpcionesRegistro(
            listas = mapOf(
                Campo.GESTION to conVacia("Elegí la gestión", opciones.gestiones),
                Campo.FUENTE to porId("Elegí la fuente", opciones.fuentes),
                Campo.FUENTE_TIPO to conVacia("Elegí el tipo", opciones.tiposFuente),
            ),
            localidades = listOf<Pair<Int?, String>>(null to SIN_LOCALIDAD) +
                opciones.localidades.map { it.id to it.etiqueta },
        )
    }

    override suspend fun traer(id: Int) = registro(admin.instituto(id))

    override suspend fun guardar(id: Int?, cambios: JsonObject): Pair<String, Registro> {
        val guardado = if (id == null) admin.agregarInstituto(cambios) else admin.guardarInstituto(id, cambios)
        return guardado.mensaje to registro(guardado.instituto)
    }

    override suspend fun borradoPrevisto(id: Int) = admin.borradoInstituto(id)

    override suspend fun borrar(id: Int) = admin.borrarInstituto(id)

    private fun registro(instituto: InstitutoEditor) = Registro(
        titulo = instituto.nombre,
        formulario = FormularioRegistro.de(instituto),
        puedeEditar = instituto.puedeEditar,
        puedeBorrar = instituto.puedeBorrar,
        instituto = instituto,
    )
}

class OrigenConvenios(private val admin: AdminRepository) : OrigenRegistro {
    override fun nuevo() = Registro(
        "Nuevo convenio", FormularioRegistro.de(null as ConvenioEditor?), puedeEditar = true, puedeBorrar = false,
    )

    override suspend fun opciones() = admin.opcionesConvenio().let { opciones ->
        OpcionesRegistro(
            mapOf(
                Campo.INSTITUTO to porId("Elegí el instituto", opciones.institutos),
                Campo.TIPO to conVacia("Elegí el tipo", opciones.tipos),
                Campo.ESTADO to opciones.estados.map { it.valor to it.etiqueta },
                Campo.PLAN to opciones.planes.map { it.valor to it.etiqueta },
                Campo.ESTADO_SUSCRIPCION to opciones.estadosSuscripcion.map { it.valor to it.etiqueta },
            ),
        )
    }

    override suspend fun traer(id: Int) = registro(admin.convenio(id))

    override suspend fun guardar(id: Int?, cambios: JsonObject): Pair<String, Registro> {
        val guardado = if (id == null) admin.agregarConvenio(cambios) else admin.guardarConvenio(id, cambios)
        return guardado.mensaje to registro(guardado.convenio)
    }

    override suspend fun borradoPrevisto(id: Int) = admin.borradoConvenio(id)

    override suspend fun borrar(id: Int) = admin.borrarConvenio(id)

    private fun registro(convenio: ConvenioEditor) = Registro(
        titulo = "${convenio.institutoNombre} — ${convenio.tipoNombre}",
        formulario = FormularioRegistro.de(convenio),
        puedeEditar = convenio.puedeEditar,
        puedeBorrar = convenio.puedeBorrar,
        convenio = convenio,
    )
}

enum class AccionRegistro { Guardar, Borrar }

data class EditorRegistroUiState(
    /** Lo guardado en el servidor; `null` hasta la primera respuesta. */
    val registro: Registro? = null,
    val opciones: OpcionesRegistro? = null,
    val formulario: FormularioRegistro = FormularioRegistro(),
    val errores: Map<String, String> = emptyMap(),
    val erroresSedes: ErroresLista = ErroresLista(),
    val errorGeneral: String? = null,
    /** La sede abierta en la hoja inferior. */
    val sede: FilaSede? = null,
    /** Sube con cada rechazo: la pantalla va al primer campo con error. */
    val rechazos: Int = 0,
    val error: Boolean = false,
    /** 403: el mensaje del servidor. */
    val sinPermiso: String? = null,
    val enviando: AccionRegistro? = null,
    val confirmarBorrado: BorradoPrevisto? = null,
    val confirmarSalir: Boolean = false,
) {
    val hayCambios: Boolean get() = registro != null && formulario != registro.formulario

    /** Se puede escribir: tiene permiso y no se está guardando. */
    val habilitado: Boolean get() = enviando == null && registro?.puedeEditar == true
}

class EditorRegistroViewModel(
    private val origen: OrigenRegistro,
    /** `null` si es uno nuevo. */
    private val id: Int?,
) : ViewModel() {

    val esNuevo: Boolean = id == null

    private val _estado = MutableStateFlow(EditorRegistroUiState())
    val estado: StateFlow<EditorRegistroUiState> = _estado.asStateFlow()

    private val _eventos = Channel<EventoEditor>(Channel.BUFFERED)
    val eventos: Flow<EventoEditor> = _eventos.receiveAsFlow()

    private var vistaUnaVez = false

    init {
        cargar()
    }

    /** Carga inicial o "Reintentar". */
    fun cargar() {
        _estado.update { it.copy(error = false) }
        viewModelScope.launch {
            try {
                coroutineScope {
                    val registro = async { if (id == null) origen.nuevo() else origen.traer(id) }
                    val opciones = async { origen.opciones() }
                    recibir(registro.await(), opciones.await())
                }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                when (error.codigo()) {
                    404 -> salirConAviso(error)
                    403 -> _estado.update { it.copy(sinPermiso = error.mensajeParaUsuario()) }
                    else -> _estado.update { it.copy(error = true) }
                }
            }
        }
    }

    /** Al volver se trae lo guardado, salvo que haya cambios sin guardar. */
    fun alVolver() {
        if (!vistaUnaVez) {
            vistaUnaVez = true
            return
        }
        if (id == null || !sePuedeRefrescar()) return
        viewModelScope.launch {
            try {
                val registro = origen.traer(id)
                // Pudo empezar a escribir mientras llegaba la respuesta.
                if (sePuedeRefrescar()) recibir(registro)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                if (error.codigo() == 404) salirConAviso(error)
            }
        }
    }

    private fun sePuedeRefrescar() = _estado.value.run {
        registro != null && !hayCambios && enviando == null && sede == null
    }

    private fun recibir(registro: Registro, opciones: OpcionesRegistro? = null) = _estado.update {
        it.copy(
            registro = registro,
            opciones = opciones ?: it.opciones,
            formulario = registro.formulario,
            errores = emptyMap(),
            erroresSedes = ErroresLista(),
            errorGeneral = null,
        )
    }

    fun cambiar(campo: String, valor: String) = _estado.update {
        if (!it.habilitado) it else it.copy(formulario = it.formulario.con(campo, valor), errores = it.errores - campo)
    }

    fun agregarSede() = editarSede(FilaSede(claveNueva(_estado.value.formulario.sedes)))

    /** Abre la hoja o actualiza lo que se está escribiendo en ella. */
    fun editarSede(fila: FilaSede) = _estado.update { it.copy(sede = fila) }

    fun aceptarSede() {
        val fila = _estado.value.sede ?: return
        cerrarHoja()
        cambiarSedes { conFila(it, fila) }
    }

    /** Una sede guardada se marca para quitar (o se desmarca); una nueva se saca. */
    fun quitarSede(fila: FilaSede) = cambiarSedes {
        if (fila.esNueva) it - fila else conFila(it, fila.copy(quitar = !fila.quitar))
    }

    fun cerrarHoja() = _estado.update { it.copy(sede = null) }

    private fun cambiarSedes(cambio: (List<FilaSede>) -> List<FilaSede>) = _estado.update {
        if (!it.habilitado) return@update it
        val sedes = cambio(it.formulario.sedes)
        it.copy(
            formulario = it.formulario.copy(sedes = sedes),
            erroresSedes = it.erroresSedes.trasCambio(it.formulario.sedes, sedes),
        )
    }

    fun guardar() {
        val estado = _estado.value
        val original = estado.registro?.formulario ?: return
        if (!estado.habilitado) return
        val locales = erroresLocales(estado.formulario)
        if (locales.isNotEmpty()) {
            _estado.update { it.copy(errores = it.errores + locales, rechazos = it.rechazos + 1) }
            viewModelScope.launch { avisar(REVISAR_CAMPOS, TipoMensaje.Error) }
            return
        }
        enviar(AccionRegistro.Guardar) {
            val (mensaje, registro) = origen.guardar(id, estado.formulario.aCambios(original))
            recibir(registro)
            avisar(mensaje, TipoMensaje.Exito)
            if (id == null) {
                _eventos.send(EventoEditor.Salir)
            } else if (estado.formulario[Campo.FUENTE_URL].isNotBlank()) {
                // La fuente recién cargada todavía no está en la lista.
                runCatching { origen.opciones() }.onSuccess { nuevas -> _estado.update { it.copy(opciones = nuevas) } }
            }
        }
    }

    /** Primero se pregunta al servidor qué se borraría, como en el admin. */
    fun pedirBorrado() {
        if (id == null) return
        enviar(AccionRegistro.Borrar) {
            val previsto = origen.borradoPrevisto(id)
            if (previsto.sePuede) {
                _estado.update { it.copy(confirmarBorrado = previsto) }
            } else {
                avisar(previsto.motivo, TipoMensaje.Aviso)
            }
        }
    }

    fun cancelarBorrado() = _estado.update { it.copy(confirmarBorrado = null) }

    fun confirmarBorrado() {
        cancelarBorrado()
        if (id == null) return
        enviar(AccionRegistro.Borrar) {
            val mensaje = origen.borrar(id)
            avisar(mensaje.texto, tipoDe(mensaje))
            _eventos.send(EventoEditor.Salir)
        }
    }

    private fun enviar(accion: AccionRegistro, pedir: suspend () -> Unit) {
        if (_estado.value.enviando != null || _estado.value.registro == null) return
        _estado.update { it.copy(enviando = accion) }
        viewModelScope.launch {
            try {
                pedir()
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                when {
                    error is HttpException && error.code() == 400 -> rechazar(error)
                    error.codigo() == 404 -> salirConAviso(error)
                    else -> avisar(error.mensajeParaUsuario(), TipoMensaje.Error)
                }
            } finally {
                _estado.update { it.copy(enviando = null) }
            }
        }
    }

    private suspend fun rechazar(error: HttpException) {
        val cuerpo = error.cuerpoDeError()
        val enCampos = parsearErroresDeCampo(cuerpo)
        _estado.update {
            val (porCampo, general) = erroresDelRegistro(enCampos, it.formulario)
            // Mientras se guarda no se puede editar: son las filas que se mandaron.
            val enviadas = filasCambiadas(it.formulario.sedes, it.registro?.formulario?.sedes.orEmpty())
            val sedes = ErroresLista.de(parsearErroresDeFilas(cuerpo, "sedes"), enviadas)
            it.copy(
                errores = porCampo,
                erroresSedes = sedes,
                errorGeneral = general
                    ?: mensajeHttp(400, cuerpo).takeIf { porCampo.isEmpty() && !sedes.hay },
                rechazos = it.rechazos + 1,
            )
        }
        avisar(REVISAR_CAMPOS, TipoMensaje.Error)
    }

    private suspend fun salirConAviso(error: Exception) {
        avisar(error.mensajeParaUsuario(), TipoMensaje.Aviso)
        _eventos.send(EventoEditor.Salir)
    }

    private suspend fun avisar(texto: String, tipo: TipoMensaje) =
        _eventos.send(EventoEditor.Mensaje(Aviso(texto, tipo)))

    /** La flecha o «Atrás»: si hay cambios, primero pregunta. */
    fun salir() {
        if (_estado.value.hayCambios) {
            _estado.update { it.copy(confirmarSalir = true) }
        } else {
            confirmarSalir()
        }
    }

    fun cancelarSalir() = _estado.update { it.copy(confirmarSalir = false) }

    fun confirmarSalir() {
        cancelarSalir()
        viewModelScope.launch { _eventos.send(EventoEditor.Salir) }
    }

    companion object {
        val FactoryInstituto = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaEditorInstituto>()
                EditorRegistroViewModel(
                    OrigenInstitutos(app.contenedor.adminRepository), ruta.id.takeIf { it != 0 },
                )
            }
        }
        val FactoryConvenio = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaEditorConvenio>()
                EditorRegistroViewModel(
                    OrigenConvenios(app.contenedor.adminRepository), ruta.id.takeIf { it != 0 },
                )
            }
        }
    }
}

private fun Exception.codigo(): Int? = (this as? HttpException)?.code()
