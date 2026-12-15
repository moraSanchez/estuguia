package ar.com.estuguia.ui.screens.test

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.api.parsearCodigoDeError
import ar.com.estuguia.data.api.parsearErroresDeCampo
import ar.com.estuguia.data.model.Cuestionario
import ar.com.estuguia.data.model.Pregunta
import ar.com.estuguia.data.model.RespuestasTest
import ar.com.estuguia.data.repository.TestRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.screens.fichas.Aviso
import ar.com.estuguia.ui.screens.fichas.Carga
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException
import kotlin.math.roundToInt

// ---------------------------------------------------------------------
// Reglas de `static/web/js/test.js` (el navegador solo pagina y muestra
// el progreso; el puntaje lo calcula el servidor).
// ---------------------------------------------------------------------

/** Paso de la presentación; los bloques van de 0 a B-1 y B es "Contanos de vos". */
const val PRESENTACION = -1

/** Máximos de los campos de "Contanos un poco de vos" (`maxlength`). */
const val MAXIMO_TEXTO_LARGO = 500
const val MAXIMO_ZONA = 80

/** Textos de la pantalla de carga, cambian cada 1,8 s. */
val TEXTOS_CARGA = listOf(
    "Calculando tu puntaje RIASEC",
    "Buscando áreas afines en el catálogo",
    "Preparando tu devolución personalizada",
)
const val INTERVALO_CARGA_MS = 1800L

/** `Math.round(((hechas + (ultimo ? 1 : 0)) / (total + 1)) * 100)`. */
fun porcentajeProgreso(respondidas: Int, total: Int, enUltimoPaso: Boolean): Int =
    (((respondidas + if (enUltimoPaso) 1 else 0).toDouble() / (total + 1)) * 100).roundToInt()

fun textoPaso(paso: Int, cantidadBloques: Int): String =
    if (paso >= cantidadBloques) "Último paso: contanos de vos" else "Bloque ${paso + 1} de $cantidadBloques"

fun textoFaltan(pendientes: Int): String = when (pendientes) {
    0 -> ""
    1 -> "Te falta 1 respuesta en este bloque"
    else -> "Te faltan $pendientes respuestas en este bloque"
}

/** Preguntas sin responder (valor 0) de un bloque. */
fun pendientesDe(bloque: List<Pregunta>, respuestas: List<Int>): Int =
    bloque.count { respuestas.getOrElse(it.indice) { 0 } == 0 }

/** Primer bloque con preguntas sin responder, o -1. */
fun primerBloqueIncompleto(bloques: List<List<Pregunta>>, respuestas: List<Int>): Int =
    bloques.indexOfFirst { pendientesDe(it, respuestas) > 0 }

/** Próxima pregunta sin responder del bloque (para bajar hasta ella), o null. */
fun siguienteSinResponder(bloque: List<Pregunta>, respuestas: List<Int>): Int? =
    bloque.firstOrNull { respuestas.getOrElse(it.indice) { 0 } == 0 }?.indice

data class TestUiState(
    val carga: Carga<Cuestionario> = Carga.Cargando,
    val paso: Int = PRESENTACION,
    /** Una por pregunta, de 1 a 5; 0 = sin responder. */
    val respuestas: List<Int> = emptyList(),
    val gusta: String = "",
    val evitar: String = "",
    val zona: String = "",
    val turno: String = "",
    val modalidad: String = "",
    /** Esperando el resultado (pantalla "Analizando tu perfil…"). */
    val analizando: Boolean = false,
    /** Sin cuenta: hay un último resultado guardado en el teléfono. */
    val hayUltimoResultado: Boolean = false,
) {
    val respondidas: Int get() = respuestas.count { it != 0 }
}

/** Qué hacer después de un envío. */
sealed interface EventoTest {
    data class VerResultado(val id: Int?) : EventoTest
    data class Mostrar(val aviso: Aviso) : EventoTest
}

class TestViewModel(
    private val repositorio: TestRepository,
    private val guardado: SavedStateHandle,
) : ViewModel() {

    private val _estado = MutableStateFlow(
        TestUiState(
            paso = guardado[CLAVE_PASO] ?: PRESENTACION,
            respuestas = guardado.get<IntArray>(CLAVE_RESPUESTAS)?.toList().orEmpty(),
            gusta = guardado[CLAVE_GUSTA] ?: "",
            evitar = guardado[CLAVE_EVITAR] ?: "",
            zona = guardado[CLAVE_ZONA] ?: "",
            turno = guardado[CLAVE_TURNO] ?: "",
            modalidad = guardado[CLAVE_MODALIDAD] ?: "",
        ),
    )
    val estado: StateFlow<TestUiState> = _estado.asStateFlow()

    private val _eventos = Channel<EventoTest>(Channel.BUFFERED)
    val eventos: Flow<EventoTest> = _eventos.receiveAsFlow()

    init {
        cargar()
    }

    fun cargar() {
        _estado.update { it.copy(carga = Carga.Cargando) }
        viewModelScope.launch {
            val carga = try {
                Carga.Lista(repositorio.cuestionario())
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                Carga.Error
            }
            val ultimo = runCatching { repositorio.ultimoInvitada() != null }.getOrDefault(false)
            actualizar { estado ->
                val total = (carga as? Carga.Lista)?.dato?.total
                // Si cambió la cantidad de preguntas, lo respondido no sirve.
                val respuestas = if (total != null && estado.respuestas.size != total) {
                    List(total) { 0 }
                } else {
                    estado.respuestas
                }
                val paso = if (respuestas === estado.respuestas) estado.paso else PRESENTACION
                estado.copy(carga = carga, respuestas = respuestas, paso = paso, hayUltimoResultado = ultimo)
            }
        }
    }

    private val cuestionario: Cuestionario? get() = (_estado.value.carga as? Carga.Lista)?.dato

    fun comenzar() = irA(0)

    fun irA(paso: Int) {
        val bloques = cuestionario?.bloques?.size ?: return
        actualizar { it.copy(paso = paso.coerceIn(0, bloques)) }
    }

    fun anterior() = irA(_estado.value.paso - 1)

    fun siguiente() {
        val datos = cuestionario ?: return
        val estado = _estado.value
        val bloque = datos.bloques.getOrNull(estado.paso) ?: return
        if (pendientesDe(bloque, estado.respuestas) == 0) irA(estado.paso + 1)
    }

    fun responder(indice: Int, valor: Int) = actualizar { estado ->
        if (indice !in estado.respuestas.indices) return@actualizar estado
        estado.copy(respuestas = estado.respuestas.toMutableList().also { it[indice] = valor })
    }

    fun cambiarGusta(texto: String) = actualizar { it.copy(gusta = texto.take(MAXIMO_TEXTO_LARGO)) }
    fun cambiarEvitar(texto: String) = actualizar { it.copy(evitar = texto.take(MAXIMO_TEXTO_LARGO)) }
    fun cambiarZona(texto: String) = actualizar { it.copy(zona = texto.take(MAXIMO_ZONA)) }
    fun elegirTurno(valor: String) = actualizar { it.copy(turno = valor) }
    fun elegirModalidad(valor: String) = actualizar { it.copy(modalidad = valor) }

    /** "Ver resultado". */
    fun enviar() {
        val datos = cuestionario ?: return
        val estado = _estado.value
        if (estado.analizando) return
        if (estado.respondidas < datos.total) {
            irA(primerBloqueIncompleto(datos.bloques, estado.respuestas).coerceAtLeast(0))
            return
        }
        _estado.update { it.copy(analizando = true) }
        viewModelScope.launch {
            try {
                val resultado = repositorio.responder(
                    RespuestasTest(
                        version = datos.version,
                        respuestas = estado.respuestas,
                        gusta = estado.gusta,
                        evitar = estado.evitar,
                        zona = estado.zona,
                        turno = estado.turno,
                        modalidad = estado.modalidad,
                    ),
                )
                // Como la web después del envío: el test queda listo para repetirlo.
                reiniciar()
                _eventos.send(EventoTest.VerResultado(resultado.id))
                cargar()
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                _estado.update { it.copy(analizando = false) }
                val cuerpo = if (error.code() == 400) {
                    runCatching { error.response()?.errorBody()?.string() }.getOrNull()
                } else {
                    null
                }
                val detalle = parsearErroresDeCampo(cuerpo)["detail"]
                val codigo = parsearCodigoDeError(cuerpo)
                when {
                    codigo == "cuestionario_actualizado" && detalle != null -> {
                        _eventos.send(EventoTest.Mostrar(Aviso(detalle, TipoMensaje.Aviso)))
                        reiniciar()
                        cargar()
                    }
                    codigo == "faltan_respuestas" && detalle != null -> {
                        _eventos.send(EventoTest.Mostrar(Aviso(detalle, TipoMensaje.Error)))
                        irA(primerBloqueIncompleto(datos.bloques, estado.respuestas).coerceAtLeast(0))
                    }
                    else -> _eventos.send(
                        EventoTest.Mostrar(Aviso(detalle ?: error.mensajeParaUsuario(), TipoMensaje.Error)),
                    )
                }
            } catch (error: Exception) {
                // Se conservan las respuestas para reintentar.
                _estado.update { it.copy(analizando = false) }
                _eventos.send(EventoTest.Mostrar(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error)))
            }
        }
    }

    private fun reiniciar() = actualizar {
        TestUiState(
            carga = it.carga,
            respuestas = List(it.respuestas.size) { 0 },
            hayUltimoResultado = it.hayUltimoResultado,
        )
    }

    /** Cambia el estado y lo guarda en [SavedStateHandle] (sobrevive a que el sistema cierre la app). */
    private fun actualizar(cambio: (TestUiState) -> TestUiState) {
        _estado.update(cambio)
        val estado = _estado.value
        guardado[CLAVE_PASO] = estado.paso
        guardado[CLAVE_RESPUESTAS] = estado.respuestas.toIntArray()
        guardado[CLAVE_GUSTA] = estado.gusta
        guardado[CLAVE_EVITAR] = estado.evitar
        guardado[CLAVE_ZONA] = estado.zona
        guardado[CLAVE_TURNO] = estado.turno
        guardado[CLAVE_MODALIDAD] = estado.modalidad
    }

    companion object {
        private const val CLAVE_PASO = "paso"
        private const val CLAVE_RESPUESTAS = "respuestas"
        private const val CLAVE_GUSTA = "gusta"
        private const val CLAVE_EVITAR = "evitar"
        private const val CLAVE_ZONA = "zona"
        private const val CLAVE_TURNO = "turno"
        private const val CLAVE_MODALIDAD = "modalidad"

        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                TestViewModel(app.contenedor.testRepository, createSavedStateHandle())
            }
        }
    }
}
