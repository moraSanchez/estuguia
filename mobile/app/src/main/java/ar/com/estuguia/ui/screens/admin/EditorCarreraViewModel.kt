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
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.api.parsearErroresDeCampo
import ar.com.estuguia.data.api.parsearErroresDeFilas
import ar.com.estuguia.data.model.CarreraEditor
import ar.com.estuguia.data.model.CarreraGuardada
import ar.com.estuguia.data.model.OpcionId
import ar.com.estuguia.data.model.OpcionesEditor
import ar.com.estuguia.data.repository.AdminRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.navigation.RutaEditorCarrera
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
import retrofit2.HttpException

enum class AccionEditor { Guardar, Publicar, Baja }

data class EditorCarreraUiState(
    /** Lo guardado en el servidor; `null` hasta la primera respuesta. */
    val carrera: CarreraEditor? = null,
    val opciones: OpcionesEditor? = null,
    val formulario: FormularioCarrera = FormularioCarrera(),
    /** El formulario sin cambios, para saber si hay algo sin guardar. */
    val original: FormularioCarrera = FormularioCarrera(),
    val errores: Map<CampoCarrera, String> = emptyMap(),
    val erroresOfertas: ErroresLista = ErroresLista(),
    val erroresPeriodos: ErroresLista = ErroresLista(),
    val errorGeneral: String? = null,
    /** La fila abierta en la hoja inferior; pasa al formulario con «Listo». */
    val oferta: FilaOferta? = null,
    val periodo: FilaPeriodo? = null,
    /** Sube con cada rechazo: la pantalla va al primer campo con error. */
    val rechazos: Int = 0,
    val fuenteNuevaAbierta: Boolean = false,
    val error: Boolean = false,
    val enviando: AccionEditor? = null,
    val confirmarBaja: Boolean = false,
    val confirmarSalir: Boolean = false,
) {
    val hayCambios: Boolean get() = formulario != original
}

sealed interface EventoEditor {
    data class Mensaje(val aviso: Aviso) : EventoEditor

    /** Se agregó una carrera: sigue en su editor. */
    data class AbrirCarrera(val id: Int) : EventoEditor

    /** Volver al catálogo. */
    data object Salir : EventoEditor
}

class EditorCarreraViewModel(
    private val admin: AdminRepository,
    private val id: Int,
) : ViewModel() {

    private val _estado = MutableStateFlow(EditorCarreraUiState())
    val estado: StateFlow<EditorCarreraUiState> = _estado.asStateFlow()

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
                val (carrera, opciones) = coroutineScope {
                    val carrera = async { admin.carrera(id) }
                    val opciones = async { admin.opcionesEditor() }
                    carrera.await() to opciones.await()
                }
                recibir(carrera, opciones)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                if (yaNoExiste(error)) salirConAviso(error) else _estado.update { it.copy(error = true) }
            }
        }
    }

    /**
     * Al volver (por ejemplo, de la ficha pública) se trae lo guardado,
     * salvo que haya cambios sin guardar: esos no se pisan.
     */
    fun alVolver() {
        if (!vistaUnaVez) {
            vistaUnaVez = true
            return
        }
        if (!sePuedeRefrescar()) return
        viewModelScope.launch {
            try {
                val carrera = admin.carrera(id)
                // Pudo empezar a escribir mientras llegaba la respuesta.
                if (sePuedeRefrescar()) recibir(carrera)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                if (yaNoExiste(error)) salirConAviso(error)
            }
        }
    }

    private fun sePuedeRefrescar() = _estado.value.run {
        carrera != null && !hayCambios && enviando == null && oferta == null && periodo == null
    }

    private fun recibir(carrera: CarreraEditor, opciones: OpcionesEditor? = null) {
        val formulario = FormularioCarrera.de(carrera)
        _estado.update {
            it.copy(
                carrera = carrera,
                // Una fuente recién cargada todavía no está en la lista.
                opciones = (opciones ?: it.opciones)?.con(OpcionId(carrera.fuente.id, carrera.fuente.etiqueta)),
                formulario = formulario,
                original = formulario,
                errores = emptyMap(),
                erroresOfertas = ErroresLista(),
                erroresPeriodos = ErroresLista(),
                errorGeneral = null,
                fuenteNuevaAbierta = false,
            )
        }
    }

    fun cambiar(cambio: (FormularioCarrera) -> FormularioCarrera) = _estado.update {
        // Mientras se guarda, la respuesta reemplaza al formulario.
        if (it.enviando != null) return@update it
        val nuevo = cambio(it.formulario)
        it.copy(
            formulario = nuevo,
            errores = it.errores - camposDistintos(it.formulario, nuevo),
            erroresOfertas = it.erroresOfertas.trasCambio(it.formulario.ofertas, nuevo.ofertas),
            erroresPeriodos = it.erroresPeriodos.trasCambio(it.formulario.periodos, nuevo.periodos),
        )
    }

    fun agregarOferta() = editarOferta(FilaOferta(claveNueva(_estado.value.formulario.ofertas)))

    /** Abre la hoja o actualiza lo que se está escribiendo en ella. */
    fun editarOferta(fila: FilaOferta) = _estado.update { it.copy(oferta = fila) }

    fun aceptarOferta() {
        val fila = _estado.value.oferta ?: return
        cerrarHoja()
        cambiar { it.copy(ofertas = conFila(it.ofertas, fila)) }
    }

    /** Una fila guardada se marca para quitar (o se desmarca); una nueva se saca. */
    fun quitarOferta(fila: FilaOferta) = cambiar {
        it.copy(
            ofertas = if (fila.esNueva) it.ofertas - fila else conFila(it.ofertas, fila.copy(quitar = !fila.quitar)),
        )
    }

    fun agregarPeriodo() = editarPeriodo(FilaPeriodo(claveNueva(_estado.value.formulario.periodos)))

    fun editarPeriodo(fila: FilaPeriodo) = _estado.update { it.copy(periodo = fila) }

    fun aceptarPeriodo() {
        val fila = _estado.value.periodo ?: return
        cerrarHoja()
        cambiar { it.copy(periodos = conFila(it.periodos, fila)) }
    }

    fun quitarPeriodo(fila: FilaPeriodo) = cambiar {
        it.copy(
            periodos = if (fila.esNueva) it.periodos - fila else conFila(it.periodos, fila.copy(quitar = !fila.quitar)),
        )
    }

    fun cerrarHoja() = _estado.update { it.copy(oferta = null, periodo = null) }

    fun alternarFuenteNueva() = _estado.update { it.copy(fuenteNuevaAbierta = !it.fuenteNuevaAbierta) }

    fun guardar() = enviar(AccionEditor.Guardar) { admin.guardarCarrera(id, cambios(publicar = false)) }

    fun publicar() = enviar(AccionEditor.Publicar) { admin.guardarCarrera(id, cambios(publicar = true)) }

    private fun cambios(publicar: Boolean) = _estado.value.run { formulario.aCambios(publicar, original) }

    fun pedirBaja() = _estado.update { if (it.enviando == null) it.copy(confirmarBaja = true) else it }

    fun cancelarBaja() = _estado.update { it.copy(confirmarBaja = false) }

    /** Como en la web, no guarda lo escrito y vuelve al catálogo. */
    fun confirmarBaja() {
        cancelarBaja()
        enviar(AccionEditor.Baja) { admin.darDeBajaCarrera(id) }
    }

    private fun enviar(accion: AccionEditor, pedir: suspend () -> CarreraGuardada) {
        if (_estado.value.enviando != null || _estado.value.carrera == null) return
        _estado.update { it.copy(enviando = accion) }
        viewModelScope.launch {
            try {
                val guardada = pedir()
                recibir(guardada.carrera)
                avisar(guardada.mensaje, TipoMensaje.Exito)
                if (accion == AccionEditor.Baja) _eventos.send(EventoEditor.Salir)
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                when {
                    error is HttpException && error.code() == 400 -> rechazar(error)
                    yaNoExiste(error) -> salirConAviso(error)
                    else -> avisar(error.mensajeParaUsuario(), TipoMensaje.Error)
                }
            } finally {
                _estado.update { it.copy(enviando = null) }
            }
        }
    }

    private suspend fun rechazar(error: HttpException) {
        val cuerpo = error.cuerpoDeError()
        val (porCampo, general) = erroresDelEditor(parsearErroresDeCampo(cuerpo))
        _estado.update {
            // Mientras se guarda no se puede editar: son las filas que se mandaron.
            val ofertas = filasCambiadas(it.formulario.ofertas, it.original.ofertas)
            val periodos = filasCambiadas(it.formulario.periodos, it.original.periodos)
            it.copy(
                errores = porCampo,
                erroresOfertas = ErroresLista.de(parsearErroresDeFilas(cuerpo, "ofertas"), ofertas),
                erroresPeriodos = ErroresLista.de(parsearErroresDeFilas(cuerpo, "periodos"), periodos),
                errorGeneral = general,
                rechazos = it.rechazos + 1,
                fuenteNuevaAbierta = it.fuenteNuevaAbierta || abreFuenteNueva(porCampo.keys),
            )
        }
        avisar(REVISAR_CAMPOS, TipoMensaje.Error)
    }

    private fun yaNoExiste(error: Exception) = (error as? HttpException)?.code() == 404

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
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaEditorCarrera>()
                EditorCarreraViewModel(app.contenedor.adminRepository, ruta.id)
            }
        }
    }
}

private fun OpcionesEditor.con(fuente: OpcionId): OpcionesEditor =
    if (fuentes.any { it.id == fuente.id }) this else copy(fuentes = listOf(fuente) + fuentes)
