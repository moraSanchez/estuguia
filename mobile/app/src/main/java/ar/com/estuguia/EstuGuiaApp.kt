package ar.com.estuguia

import android.app.Application
import androidx.datastore.preferences.preferencesDataStoreFile
import ar.com.estuguia.data.api.ClienteApi
import ar.com.estuguia.data.local.Archivos
import ar.com.estuguia.data.local.SesionStore
import ar.com.estuguia.data.repository.AdminRepository
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.data.repository.ComunidadRepository
import ar.com.estuguia.data.repository.CatalogoRepository
import ar.com.estuguia.data.repository.CuentaRepository
import ar.com.estuguia.data.repository.FichasRepository
import ar.com.estuguia.data.repository.PerfilRepository
import ar.com.estuguia.data.repository.TestRepository

/** Application: arma las dependencias una sola vez (inyección manual). */
class EstuGuiaApp : Application() {

    lateinit var contenedor: Contenedor
        private set

    override fun onCreate() {
        super.onCreate()
        contenedor = Contenedor(this)
    }
}

class Contenedor(app: Application) {
    init {
        // Versiones anteriores guardaban acá el último test hecho sin cuenta.
        app.preferencesDataStoreFile("test").delete()
    }

    private val sesionStore = SesionStore(app)
    private val api = ClienteApi.crear(sesionStore)

    val authRepository = AuthRepository(api, sesionStore)
    val catalogoRepository = CatalogoRepository(api)
    val fichasRepository = FichasRepository(api)
    val perfilRepository = PerfilRepository(api)
    val cuentaRepository = CuentaRepository(api, perfilRepository)
    val testRepository = TestRepository(api)
    val archivos = Archivos(app)
    val comunidadRepository = ComunidadRepository(api)
    val adminRepository = AdminRepository(api, perfilRepository)
}
