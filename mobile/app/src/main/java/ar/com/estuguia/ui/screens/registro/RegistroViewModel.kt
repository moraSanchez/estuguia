package ar.com.estuguia.ui.screens.registro

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.api.parsearErroresDeCampo
import ar.com.estuguia.data.model.Reenvio
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.ui.screens.acceso.AvisoActivacion
import ar.com.estuguia.ui.screens.acceso.esRegistroPendiente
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

sealed interface EventoRegistro {
    data class CuentaCreada(val aviso: AvisoActivacion) : EventoRegistro

    data class Reenviado(val email: String, val reenvio: Reenvio) : EventoRegistro
}

data class RegistroUiState(
    val datos: DatosRegistro = DatosRegistro(),
    val cargando: Boolean = false,
    val errores: Map<CampoRegistro, String> = emptyMap(),
    /** Error que no corresponde a un campo (red, servidor, límite). */
    val errorGeneral: String? = null,
    /** Correo con un registro que espera la activación (caja ámbar). */
    val emailPendiente: String? = null,
    val reenviando: Boolean = false,
) {
    val puedeEnviar: Boolean
        get() = !cargando &&
            datos.nombre.isNotBlank() &&
            datos.apellido.isNotBlank() &&
            datos.email.isNotBlank() &&
            datos.password.isNotEmpty()
}

class RegistroViewModel(private val authRepository: AuthRepository) : ViewModel() {

    private val _estado = MutableStateFlow(RegistroUiState())
    val estado: StateFlow<RegistroUiState> = _estado.asStateFlow()

    /** Cuenta creada o reenvío pedido: la pantalla va a «Revisá tu correo». */
    private val _eventos = Channel<EventoRegistro>(Channel.BUFFERED)
    val eventos: Flow<EventoRegistro> = _eventos.receiveAsFlow()

    fun cambiarTexto(campo: CampoRegistro, valor: String) = _estado.update {
        val datos = when (campo) {
            CampoRegistro.Nombre -> it.datos.copy(nombre = valor)
            CampoRegistro.Apellido -> it.datos.copy(apellido = valor)
            CampoRegistro.Email -> it.datos.copy(email = valor)
            CampoRegistro.Password -> it.datos.copy(password = valor)
            CampoRegistro.Mayor18, CampoRegistro.Terminos -> it.datos
        }
        val pendiente = it.emailPendiente.takeUnless { campo == CampoRegistro.Email }
        it.copy(datos = datos, errores = it.errores - campo, errorGeneral = null, emailPendiente = pendiente)
    }

    fun cambiarCasilla(campo: CampoRegistro, valor: Boolean) = _estado.update {
        val datos = when (campo) {
            CampoRegistro.Mayor18 -> it.datos.copy(declaraMayor18 = valor)
            CampoRegistro.Terminos -> it.datos.copy(aceptaTerminos = valor)
            else -> it.datos
        }
        it.copy(datos = datos, errores = it.errores - campo, errorGeneral = null)
    }

    /**
     * Como la web, la cuenta queda pendiente hasta abrir el enlace del
     * correo: si sale bien, la pantalla pasa a «Revisá tu correo».
     */
    fun crearCuenta() {
        val actual = _estado.value
        if (!actual.puedeEnviar) return
        val errores = validarRegistro(actual.datos)
        if (errores.isNotEmpty()) {
            _estado.update { it.copy(errores = errores, errorGeneral = null) }
            return
        }
        _estado.update { it.copy(cargando = true, errores = emptyMap(), errorGeneral = null, emailPendiente = null) }
        viewModelScope.launch {
            val datos = actual.datos
            try {
                val pendiente = authRepository.registrar(
                    nombre = datos.nombreCompleto,
                    email = datos.email,
                    password = datos.password,
                    declaraMayor18 = datos.declaraMayor18,
                    aceptaTerminos = datos.aceptaTerminos,
                )
                _estado.value = RegistroUiState()
                _eventos.send(
                    EventoRegistro.CuentaCreada(
                        AvisoActivacion(pendiente.email, pendiente.esperaSegundos, pendiente.validezHoras),
                    ),
                )
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                val leido = error.erroresRegistro()
                _estado.update {
                    it.copy(
                        cargando = false,
                        errores = leido.campos,
                        errorGeneral = leido.general,
                        emailPendiente = datos.email.trim().lowercase().takeIf { leido.pendiente },
                    )
                }
            }
        }
    }

    /** «Reenviar el correo de activación» de la caja ámbar. */
    fun reenviarActivacion() {
        val email = _estado.value.emailPendiente ?: return
        if (_estado.value.reenviando) return
        _estado.update { it.copy(reenviando = true) }
        viewModelScope.launch {
            try {
                val reenvio = authRepository.reenviarActivacion(email)
                _estado.update { it.copy(reenviando = false) }
                _eventos.send(EventoRegistro.Reenviado(email, reenvio))
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                _estado.update { it.copy(reenviando = false, errorGeneral = error.mensajeParaUsuario()) }
            }
        }
    }

    private class ErroresLeidos(
        val campos: Map<CampoRegistro, String>,
        val general: String?,
        val pendiente: Boolean = false,
    )

    /** Reparte los errores del backend entre los campos y un aviso general. */
    private fun Exception.erroresRegistro(): ErroresLeidos {
        val http = this as? HttpException
        if (http == null || http.code() != 400) return ErroresLeidos(emptyMap(), mensajeParaUsuario())
        val cuerpo = try {
            http.response()?.errorBody()?.string()
        } catch (_: Exception) {
            null
        }
        val crudos = parsearErroresDeCampo(cuerpo)
        val campos = crudos.mapNotNull { (clave, mensaje) ->
            CampoRegistro.desdeClave(clave)?.let { it to mensaje }
        }.toMap()
        val otros = crudos.filterKeys { CampoRegistro.desdeClave(it) == null }.values
        val general = otros.joinToString(" ").ifBlank { null }
            ?: if (campos.isEmpty()) "Revisá los datos ingresados." else null
        return ErroresLeidos(campos, general, pendiente = esRegistroPendiente(cuerpo))
    }

    companion object {
        val Factory = viewModelFactory {
            initializer {
                val app = this[APPLICATION_KEY] as EstuGuiaApp
                RegistroViewModel(app.contenedor.authRepository)
            }
        }
    }
}
