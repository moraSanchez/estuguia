package ar.com.estuguia

import android.app.Application
import ar.com.estuguia.data.api.ClienteApi
import ar.com.estuguia.data.local.SesionStore
import ar.com.estuguia.data.repository.AuthRepository
import ar.com.estuguia.data.repository.CarrerasRepository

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
    private val sesionStore = SesionStore(app)
    private val api = ClienteApi.crear(sesionStore)

    val authRepository = AuthRepository(api, sesionStore)
    val carrerasRepository = CarrerasRepository(api)
}
