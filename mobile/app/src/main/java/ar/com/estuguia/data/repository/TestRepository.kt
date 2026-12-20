package ar.com.estuguia.data.repository

import ar.com.estuguia.data.api.EstuGuiaApi
import ar.com.estuguia.data.model.Cuestionario
import ar.com.estuguia.data.model.Regeneracion
import ar.com.estuguia.data.model.RespuestasTest
import ar.com.estuguia.data.model.ResultadoHistorial
import ar.com.estuguia.data.model.ResultadoTest
import retrofit2.HttpException

/**
 * Test vocacional (RF07, RF08, RF21). Requiere sesión: el puntaje lo
 * calcula el servidor y el resultado queda en el historial.
 */
class TestRepository(private val api: EstuGuiaApi) {

    suspend fun cuestionario(): Cuestionario = api.cuestionario()

    suspend fun responder(respuestas: RespuestasTest): ResultadoTest = api.responderTest(respuestas)

    suspend fun resultado(id: Int): ResultadoTest = api.resultadoTest(id)

    suspend fun regenerar(id: Int): Regeneracion = api.regenerarResultado(id)

    suspend fun historial(): List<ResultadoHistorial> = api.historialTest()

    suspend fun borrar(id: Int) {
        val respuesta = api.borrarResultado(id)
        // 404: ya no estaba (por ejemplo, borrado desde la web).
        if (!respuesta.isSuccessful && respuesta.code() != 404) throw HttpException(respuesta)
    }
}
