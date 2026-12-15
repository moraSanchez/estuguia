package ar.com.estuguia.data.local

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

/** Tokens JWT y datos mínimos del usuario logueado. */
data class Sesion(
    val access: String,
    val refresh: String,
    val nombre: String,
    val email: String,
    /** Equipo de EstuGuía, hasta que llega el perfil (pestaña Admin). */
    val esEquipo: Boolean = false,
)

private val Context.dataStoreSesion: DataStore<Preferences>
    by preferencesDataStore(name = "sesion")

/**
 * Guarda la sesión en DataStore. El archivo queda excluido del backup
 * (ver `res/xml/backup_rules.xml` y `data_extraction_rules.xml`).
 *
 * También recuerda si la persona eligió explorar sin cuenta (modo
 * invitado), para no volver a mostrarle el login cada vez que abre la app.
 *
 * Sin «Mantener sesión iniciada» la sesión queda solo en memoria: dura
 * hasta que se cierra la app, como la cookie de sesión de la web.
 */
class SesionStore(context: Context) {

    private val dataStore = context.applicationContext.dataStoreSesion

    /** La sesión que no se guarda en el teléfono. */
    private val enMemoria = MutableStateFlow<Sesion?>(null)

    val sesion: Flow<Sesion?> = combine(dataStore.data.map { it.aSesion() }, enMemoria) { guardada, memoria ->
        memoria ?: guardada
    }.distinctUntilChanged()

    /** `true` si eligió explorar sin cuenta y todavía no inició sesión. */
    val modoInvitado: Flow<Boolean> = dataStore.data
        .map { it[MODO_INVITADO] == true }
        .distinctUntilChanged()

    suspend fun sesionActual(): Sesion? = sesion.first()

    /**
     * Guarda la sesión y deja el modo invitado. Con [recordar] en `false`
     * la sesión queda solo en memoria (y se borra la guardada, si había).
     */
    suspend fun guardar(sesion: Sesion, recordar: Boolean = true) {
        if (!recordar) enMemoria.value = sesion
        dataStore.edit {
            if (recordar) {
                it[ACCESS] = sesion.access
                it[REFRESH] = sesion.refresh
                it[NOMBRE] = sesion.nombre
                it[EMAIL] = sesion.email
                it[ES_EQUIPO] = sesion.esEquipo
            } else {
                it.remove(ACCESS)
                it.remove(REFRESH)
                it.remove(NOMBRE)
                it.remove(EMAIL)
                it.remove(ES_EQUIPO)
            }
            it.remove(MODO_INVITADO)
        }
        if (recordar) enMemoria.value = null
    }

    suspend fun actualizarTokens(access: String, refresh: String) {
        val memoria = enMemoria.value
        if (memoria != null) {
            enMemoria.value = memoria.copy(access = access, refresh = refresh)
            return
        }
        dataStore.edit {
            it[ACCESS] = access
            it[REFRESH] = refresh
        }
    }

    /** Guarda si la cuenta sigue siendo del equipo, según el último perfil. */
    suspend fun actualizarEsEquipo(esEquipo: Boolean) {
        if (sesionActual()?.esEquipo in listOf(null, esEquipo)) return
        val memoria = enMemoria.value
        if (memoria != null) {
            enMemoria.value = memoria.copy(esEquipo = esEquipo)
            return
        }
        dataStore.edit { if (it[ACCESS] != null) it[ES_EQUIPO] = esEquipo }
    }

    suspend fun activarModoInvitado() {
        dataStore.edit { it[MODO_INVITADO] = true }
    }

    /**
     * Borra todo, también el modo invitado: la app vuelve al login. Con
     * [quedarComoInvitada] sigue explorando sin cuenta, como la web después
     * de "Salir"; se hace en un solo cambio para no pasar por el login.
     */
    suspend fun borrar(quedarComoInvitada: Boolean = false) {
        enMemoria.value = null
        dataStore.edit {
            it.clear()
            if (quedarComoInvitada) it[MODO_INVITADO] = true
        }
    }

    private fun Preferences.aSesion(): Sesion? {
        val access = this[ACCESS] ?: return null
        val refresh = this[REFRESH] ?: return null
        return Sesion(access, refresh, this[NOMBRE].orEmpty(), this[EMAIL].orEmpty(), this[ES_EQUIPO] == true)
    }

    private companion object {
        val ACCESS = stringPreferencesKey("access")
        val REFRESH = stringPreferencesKey("refresh")
        val NOMBRE = stringPreferencesKey("nombre")
        val EMAIL = stringPreferencesKey("email")
        val ES_EQUIPO = booleanPreferencesKey("es_equipo")
        val MODO_INVITADO = booleanPreferencesKey("modo_invitado")
    }
}
