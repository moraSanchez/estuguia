package ar.com.estuguia.ui.screens.test

import androidx.compose.ui.graphics.Color
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import androidx.navigation.toRoute
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.model.Regeneracion
import ar.com.estuguia.data.model.ResultadoTest
import ar.com.estuguia.data.repository.TestRepository
import ar.com.estuguia.ui.componentes.TipoMensaje
import ar.com.estuguia.ui.navigation.RutaResultadoTest
import ar.com.estuguia.ui.screens.fichas.Aviso
import ar.com.estuguia.ui.screens.fichas.Carga
import ar.com.estuguia.ui.theme.EstuColores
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
import kotlin.math.cos
import kotlin.math.round
import kotlin.math.sin

// ---------------------------------------------------------------------
// Reglas de presentación de `web/views_test.py`
// ---------------------------------------------------------------------

/** Orden de las dimensiones en el radar (`riasec.ORDEN`). */
val ORDEN_RIASEC = listOf("R", "I", "A", "S", "E", "C")

/** `COLORES`: barra, fondo suave y texto de cada letra. */
data class ColoresDimension(val barra: Color, val fondo: Color, val texto: Color)

fun coloresDimension(letra: String): ColoresDimension = when (letra) {
    "R" -> ColoresDimension(EstuColores.Amber500, EstuColores.Amber50, EstuColores.Amber700)
    "I" -> ColoresDimension(EstuColores.Brand600, EstuColores.Brand50, EstuColores.Brand700)
    "A" -> ColoresDimension(EstuColores.Rose500, EstuColores.Rose50, EstuColores.Rose600)
    "S" -> ColoresDimension(EstuColores.Emerald500, EstuColores.Emerald50, EstuColores.Emerald700)
    "E" -> ColoresDimension(EstuColores.Indigo600, EstuColores.Indigo50, EstuColores.Indigo600)
    else -> ColoresDimension(EstuColores.Slate500, EstuColores.Slate100, EstuColores.Slate700)
}

/**
 * `_radar(centro=120, radio=86)`: punto del eje [indice] a una
 * [proporcion] del radio, en el `viewBox` de 240 × 240 (redondeado a 1
 * decimal como la web).
 */
fun puntoRadar(indice: Int, proporcion: Double, centro: Double = 120.0, radio: Double = 86.0): Pair<Double, Double> {
    val angulo = Math.toRadians(-90.0 + indice * 60)
    fun r(v: Double) = round(v * 10) / 10
    return r(centro + radio * proporcion * cos(angulo)) to r(centro + radio * proporcion * sin(angulo))
}

/** Polígono del perfil: un punto por dimensión, en el orden R-I-A-S-E-C. */
fun poligonoPerfil(puntajes: Map<String, Int>): List<Pair<Double, Double>> =
    ORDEN_RIASEC.mapIndexed { i, letra -> puntoRadar(i, (puntajes[letra] ?: 0) / 100.0) }

/** `capfirst` + punto final, como `{{ d.le_gusta|capfirst }}.`. */
fun conMayuscula(texto: String): String = texto.replaceFirstChar { it.uppercase() } + "."

/** Parámetros del buscador (`_url_buscar`): área y preferencias de cursada. */
data class EnlaceBuscar(val area: Int?, val turno: String?, val modalidad: String?)

fun enlaceBuscar(area: Int?, turno: String, modalidad: String): EnlaceBuscar =
    if (area == null) {
        EnlaceBuscar(null, null, null)
    } else {
        EnlaceBuscar(area, turno.ifBlank { null }, modalidad.ifBlank { null })
    }

fun avisoRegeneracion(regeneracion: Regeneracion): Aviso? =
    regeneracion.mensaje.takeIf { it.isNotBlank() }?.let {
        // En la web, "info" y "success" se ven igual (tilde verde).
        Aviso(it, TipoMensaje.Exito)
    }

// ---------------------------------------------------------------------

data class ResultadoUiState(
    val carga: Carga<ResultadoTest> = Carga.Cargando,
    val regenerando: Boolean = false,
)

class ResultadoTestViewModel(
    private val repositorio: TestRepository,
    /** `null`: el último resultado sin cuenta, guardado en el teléfono. */
    private val id: Int?,
) : ViewModel() {

    private val _estado = MutableStateFlow(ResultadoUiState())
    val estado: StateFlow<ResultadoUiState> = _estado.asStateFlow()

    private val _avisos = Channel<Aviso>(Channel.BUFFERED)
    val avisos: Flow<Aviso> = _avisos.receiveAsFlow()

    init {
        cargar()
    }

    fun cargar() {
        _estado.update { it.copy(carga = Carga.Cargando) }
        viewModelScope.launch {
            val carga = try {
                val resultado = if (id != null) repositorio.resultado(id) else repositorio.ultimoInvitada()
                if (resultado != null) Carga.Lista(resultado) else Carga.NoEncontrada
            } catch (error: CancellationException) {
                throw error
            } catch (error: HttpException) {
                if (error.code() == 404) Carga.NoEncontrada else Carga.Error
            } catch (_: Exception) {
                Carga.Error
            }
            _estado.update { it.copy(carga = carga) }
        }
    }

    /** "Regenerar análisis con IA": mismas áreas y carreras, el puntaje no cambia. */
    fun regenerar() {
        val actual = (_estado.value.carga as? Carga.Lista)?.dato ?: return
        if (_estado.value.regenerando) return
        _estado.update { it.copy(regenerando = true) }
        viewModelScope.launch {
            try {
                val regeneracion = if (id != null) {
                    repositorio.regenerar(id)
                } else {
                    repositorio.regenerarInvitada(actual.ficha ?: return@launch)
                }
                _estado.update { it.copy(carga = Carga.Lista(regeneracion.test)) }
                avisoRegeneracion(regeneracion)?.let { _avisos.send(it) }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _avisos.send(Aviso(error.mensajeParaUsuario(), TipoMensaje.Error))
            } finally {
                _estado.update { it.copy(regenerando = false) }
            }
        }
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                val ruta = createSavedStateHandle().toRoute<RutaResultadoTest>()
                ResultadoTestViewModel(app.contenedor.testRepository, ruta.id)
            }
        }
    }
}
