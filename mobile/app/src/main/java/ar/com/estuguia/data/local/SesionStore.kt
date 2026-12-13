package ar.com.estuguia.data.local

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

/** Tokens JWT y datos mínimos del usuario logueado. */
data class Sesion(
    val access: String,
    val refresh: String,
    val nombre: String,
    val email: String,
)

private val Context.dataStoreSesion: DataStore<Preferences>
    by preferencesDataStore(name = "sesion")

/**
 * Guarda la sesión en DataStore. El archivo queda excluido del backup
 * (ver `res/xml/backup_rules.xml` y `data_extraction_rules.xml`).
 */
class SesionStore(context: Context) {

    private val dataStore = context.applicationContext.dataStoreSesion

    val sesion: Flow<Sesion?> = dataStore.data
        .map { it.aSesion() }
        .distinctUntilChanged()

    suspend fun sesionActual(): Sesion? = sesion.first()

    suspend fun guardar(sesion: Sesion) {
        dataStore.edit {
            it[ACCESS] = sesion.access
            it[REFRESH] = sesion.refresh
            it[NOMBRE] = sesion.nombre
            it[EMAIL] = sesion.email
        }
    }

    suspend fun actualizarTokens(access: String, refresh: String) {
        dataStore.edit {
            it[ACCESS] = access
            it[REFRESH] = refresh
        }
    }

    suspend fun borrar() {
        dataStore.edit { it.clear() }
    }

    private fun Preferences.aSesion(): Sesion? {
        val access = this[ACCESS] ?: return null
        val refresh = this[REFRESH] ?: return null
        return Sesion(access, refresh, this[NOMBRE].orEmpty(), this[EMAIL].orEmpty())
    }

    private companion object {
        val ACCESS = stringPreferencesKey("access")
        val REFRESH = stringPreferencesKey("refresh")
        val NOMBRE = stringPreferencesKey("nombre")
        val EMAIL = stringPreferencesKey("email")
    }
}
