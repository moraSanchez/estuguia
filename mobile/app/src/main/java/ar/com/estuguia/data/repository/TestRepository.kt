package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.ClienteApi
import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.local.SesionStore
import ar.com.estuguia.data.local.TestStore
import ar.com.estuguia.data.model.Cuestionario
import ar.com.estuguia.data.model.FichaInvitada
import ar.com.estuguia.data.model.Regeneracion
import ar.com.estuguia.data.model.RespuestasTest
import ar.com.estuguia.data.model.ResultadoHistorial
import ar.com.estuguia.data.model.ResultadoTest
import retrofit2.HttpException

/**
 * Test vocacional (RF07, RF08, RF21). El puntaje lo calcula siempre el
 * servidor. Sin sesión, el último resultado queda guardado en el teléfono
 * (como en la sesión del navegador de la web) con su `ficha` firmada, que
 * sirve para regenerar el análisis con IA.
 */
class TestRepository(
    private val api: EstuGuiaApi,
    private val sesionStore: SesionStore,
    private val testStore: TestStore,
) {

    /** El identificador anónimo solo viaja sin sesión. */
    private suspend fun dispositivo(): String? =
        if (sesionStore.sesionActual() == null) testStore.dispositivo() else null

    suspend fun cuestionario(): Cuestionario = api.cuestionario(dispositivo())

    suspend fun responder(respuestas: RespuestasTest): ResultadoTest {
        val resultado = api.responderTest(dispositivo(), respuestas)
        if (resultado.id == null) guardarUltimo(resultado)
        return resultado
    }

    /** Último resultado sin cuenta guardado en el teléfono, si hay. */
    suspend fun ultimoInvitada(): ResultadoTest? = testStore.ultimoResultado()?.let {
        runCatching { ClienteApi.json.decodeFromString(ResultadoTest.serializer(), it) }.getOrNull()
    }

    suspend fun resultado(id: Int): ResultadoTest = api.resultadoTest(id)

    suspend fun regenerar(id: Int): Regeneracion = api.regenerarResultado(id)

    suspend fun regenerarInvitada(ficha: String): Regeneracion {
        val regeneracion = api.regenerarInvitada(dispositivo(), FichaInvitada(ficha))
        guardarUltimo(regeneracion.test)
        return regeneracion
    }

    suspend fun historial(): List<ResultadoHistorial> = api.historialTest()

    suspend fun borrar(id: Int) {
        val respuesta = api.borrarResultado(id)
        // 404: ya no estaba (por ejemplo, borrado desde la web).
        if (!respuesta.isSuccessful && respuesta.code() != 404) throw HttpException(respuesta)
    }

    private suspend fun guardarUltimo(resultado: ResultadoTest) {
        testStore.guardarUltimoResultado(ClienteApi.json.encodeToString(ResultadoTest.serializer(), resultado))
    }
}
