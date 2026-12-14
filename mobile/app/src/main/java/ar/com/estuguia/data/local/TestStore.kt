package ar.com.estuguia.data.local

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.first
import java.util.UUID

private val Context.dataStoreTest: DataStore<Preferences>
    by preferencesDataStore(name = "test")

/**
 * Datos del test sin cuenta, como la sesión del navegador en la web:
 * - un identificador anónimo y al azar del teléfono, que solo cuenta el
 *   cupo diario de devoluciones con IA (no identifica a la persona);
 * - el último resultado (JSON con su `ficha` firmada por el servidor).
 *
 * El archivo queda excluido del backup.
 */
class TestStore(context: Context) {

    private val dataStore = context.applicationContext.dataStoreTest

    suspend fun dispositivo(): String {
        dataStore.data.first()[DISPOSITIVO]?.let { return it }
        val nuevo = UUID.randomUUID().toString()
        dataStore.edit { if (it[DISPOSITIVO] == null) it[DISPOSITIVO] = nuevo }
        return dataStore.data.first()[DISPOSITIVO] ?: nuevo
    }

    suspend fun ultimoResultado(): String? = dataStore.data.first()[ULTIMO_RESULTADO]

    suspend fun guardarUltimoResultado(json: String) {
        dataStore.edit { it[ULTIMO_RESULTADO] = json }
    }

    private companion object {
        val DISPOSITIVO = stringPreferencesKey("dispositivo")
        val ULTIMO_RESULTADO = stringPreferencesKey("ultimo_resultado")
    }
}
