package ar.com.estuguia.ui.screens.registro

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider.AndroidViewModelFactory.Companion.APPLICATION_KEY
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import ar.com.estuguia.EstuGuiaApp
import ar.com.estuguia.data.api.erroresDeCampo
import ar.com.estuguia.data.api.mensajeParaUsuario
import ar.com.estuguia.data.repository.AuthRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException

data class RegistroUiState(
    val datos: DatosRegistro = DatosRegistro(),
    val cargando: Boolean = false,
    val errores: Map<CampoRegistro, String> = emptyMap(),
    /** Error que no corresponde a un campo (red, servidor, límite). */
    val errorGeneral: String? = null,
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

    fun cambiarTexto(campo: CampoRegistro, valor: String) = _estado.update {
        val datos = when (campo) {
            CampoRegistro.Nombre -> it.datos.copy(nombre = valor)
            CampoRegistro.Apellido -> it.datos.copy(apellido = valor)
            CampoRegistro.Email -> it.datos.copy(email = valor)
            CampoRegistro.Password -> it.datos.copy(password = valor)
            CampoRegistro.Mayor18, CampoRegistro.Terminos -> it.datos
        }
        it.copy(datos = datos, errores = it.errores - campo, errorGeneral = null)
    }

    fun cambiarCasilla(campo: CampoRegistro, valor: Boolean) = _estado.update {
        val datos = when (campo) {
            CampoRegistro.Mayor18 -> it.datos.copy(declaraMayor18 = valor)
            CampoRegistro.Terminos -> it.datos.copy(aceptaTerminos = valor)
            else -> it.datos
        }
        it.copy(datos = datos, errores = it.errores - campo, errorGeneral = null)
    }

    /** Si sale bien, la sesión se guarda y la navegación cambia sola. */
    fun crearCuenta() {
        val actual = _estado.value
        if (!actual.puedeEnviar) return
        val errores = validarRegistro(actual.datos)
        if (errores.isNotEmpty()) {
            _estado.update { it.copy(errores = errores, errorGeneral = null) }
            return
        }
        _estado.update { it.copy(cargando = true, errores = emptyMap(), errorGeneral = null) }
        viewModelScope.launch {
            val datos = actual.datos
            try {
                authRepository.registrar(
                    nombre = datos.nombreCompleto,
                    email = datos.email,
                    password = datos.password,
                    declaraMayor18 = datos.declaraMayor18,
                    aceptaTerminos = datos.aceptaTerminos,
                )
                _estado.update { it.copy(cargando = false) }
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                val (campos, general) = error.erroresRegistro()
                _estado.update {
                    it.copy(cargando = false, errores = campos, errorGeneral = general)
                }
            }
        }
    }

    /** Reparte los errores del backend entre los campos y un aviso general. */
    private fun Exception.erroresRegistro(): Pair<Map<CampoRegistro, String>, String?> {
        val http = this as? HttpException
        if (http == null || http.code() != 400) return emptyMap<CampoRegistro, String>() to mensajeParaUsuario()
        val crudos = http.erroresDeCampo()
        val campos = crudos.mapNotNull { (clave, mensaje) ->
            CampoRegistro.desdeClave(clave)?.let { it to mensaje }
        }.toMap()
        val otros = crudos.filterKeys { CampoRegistro.desdeClave(it) == null }.values
        val general = otros.joinToString(" ").ifBlank { null }
            ?: if (campos.isEmpty()) "Revisá los datos ingresados." else null
        return campos to general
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
