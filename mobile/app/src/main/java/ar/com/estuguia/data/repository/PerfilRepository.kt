package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.PerfilResumen
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Datos de la cuenta para la barra superior (nombre para mostrar,
 * iniciales y consultas sin leer). Se refrescan al entrar y al volver a
 * la app; si falla la red se mantiene lo último que se tenía.
 */
class PerfilRepository(private val api: EstuGuiaApi) {

    private val _resumen = MutableStateFlow<PerfilResumen?>(null)
    val resumen: StateFlow<PerfilResumen?> = _resumen.asStateFlow()

    suspend fun actualizar() {
        try {
            _resumen.value = api.perfil()
        } catch (error: CancellationException) {
            throw error
        } catch (_: Exception) {
            // Sin conexión o sesión vencida: la barra usa los datos guardados.
        }
    }

    fun olvidar() {
        _resumen.value = null
    }
}
