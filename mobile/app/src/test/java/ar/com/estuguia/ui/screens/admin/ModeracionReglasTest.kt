package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.Moderacion
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ModeracionReglasTest {

    private val json = Json { ignoreUnknownKeys = true }

    private val datos = json.decodeFromString<Moderacion>(
        """
        {"resumen": {"pendientes": 1, "denunciadas": 1, "ocultas": 0, "respuestas": 1, "por_revisar": 3},
         "filtro": "denunciadas",
         "filtros": [{"valor": "denunciadas", "etiqueta": "Con denuncias", "cantidad": 1},
                     {"valor": "publicadas", "etiqueta": "Publicadas", "cantidad": null}],
         "pagina": 1, "paginas": 1,
         "publicaciones": [
           {"id": 7, "titulo": "Muy bueno", "texto": "Lo recomiendo.", "autor": "Lucía M.",
            "autor_email": "lucia@example.com", "relacion_nombre": "Egresado/a",
            "creada_en": "2027-03-05T09:05:00-03:00", "tipo": "resena", "tipo_nombre": "Reseña",
            "categoria_nombre": "", "estado": "publicada", "estado_nombre": "Publicada",
            "instituto": "Instituto de Prueba", "puntaje": 4, "moderada_por": "Agustina",
            "denuncias": [{"id": 1, "motivo": "", "creada_en": "2027-03-06T18:30:00-03:00"}],
            "acciones": ["rechazar", "ocultar", "desestimar", "eliminar", "accion_futura"]}],
         "respuestas": [
           {"id": 3, "publicacion_titulo": "¿Turno noche?", "texto": "Sí.", "autor": "Luna",
            "autor_email": "luna@example.com", "relacion_nombre": "Estudiante",
            "creada_en": "2027-03-05T12:05:00Z", "estado": "publicada", "estado_nombre": "Publicada",
            "denuncias": [{"id": 4, "motivo": "Insultos o agresión", "creada_en": "2027-03-06T10:00:00-03:00"}]}]}
        """,
    )
    private val resena = datos.publicaciones.single()
    private val consulta = resena.copy(
        tipoNombre = "Consulta", categoriaNombre = "Cursada", instituto = null, puntaje = null, moderadaPor = null,
    )

    @Test
    fun `los botones son los del servidor y en su orden`() {
        assertEquals(
            listOf("Rechazar", "Ocultar", "Desestimar denuncias", "Eliminar"),
            accionesDe(resena).map { it.etiqueta },
        )
    }

    @Test
    fun `botones de la respuesta segun su estado`() {
        val publicada = datos.respuestas.single()
        assertEquals(
            listOf("Desestimar denuncias", "Rechazar", "Eliminar"),
            accionesDe(publicada).map { it.etiqueta },
        )
        val oculta = publicada.copy(estado = "pendiente", estadoNombre = "Pendiente")
        assertEquals(listOf("Publicar", "Rechazar", "Eliminar"), accionesDe(oculta).map { it.etiqueta })
        // Las dos variantes envían la misma acción.
        assertEquals(listOf("publicar", "rechazar", "eliminar"), accionesDe(publicada).map { it.clave })
        assertEquals(listOf("publicar", "rechazar", "eliminar"), accionesDe(oculta).map { it.clave })
        assertEquals("Insultos o agresión", motivoDe(publicada.denuncias.single()))
    }

    @Test
    fun `solo eliminar pide confirmacion`() {
        ObjetoModeracion.entries.forEach { objeto ->
            (AccionModeracion.entries - AccionModeracion.Eliminar).forEach { accion ->
                assertNull(textoConfirmacion(PedidoModeracion(objeto, 1, accion)))
            }
        }
        assertEquals(
            "¿Eliminar esta publicación con sus respuestas y denuncias? No se puede deshacer.",
            textoConfirmacion(PedidoModeracion(ObjetoModeracion.Publicacion, 1, AccionModeracion.Eliminar)),
        )
        assertEquals(
            "¿Eliminar esta respuesta? No se puede deshacer.",
            textoConfirmacion(PedidoModeracion(ObjetoModeracion.Respuesta, 1, AccionModeracion.Eliminar)),
        )
    }

    @Test
    fun `etiquetas de la publicacion`() {
        assertEquals("Reseña", textoTipo(resena))
        assertEquals("Consulta · Cursada", textoTipo(consulta))
        assertEquals("Instituto de Prueba · 4/5", textoInstituto(resena))
        assertNull(textoInstituto(consulta))
        assertEquals("1 denuncia", textoDenuncias(1))
        assertEquals("2 denuncias", textoDenuncias(2))
    }

    @Test
    fun `pie con correo, relacion, fecha y quien la modero`() {
        assertEquals(
            "Lucía M. (lucia@example.com) · Egresado/a · 05/03/2027 09:05 · moderada por Agustina",
            pieDe(resena),
        )
        assertEquals("Lucía M. (lucia@example.com) · Egresado/a · 05/03/2027 09:05", pieDe(consulta))
        // 12:05 UTC son las 09:05 en Buenos Aires.
        assertEquals(
            "Luna (luna@example.com) · Estudiante · 05/03/2027 09:05 · Publicada",
            pieDe(datos.respuestas.single()),
        )
    }

    @Test
    fun `denuncia sin motivo y con fecha corta`() {
        val denuncia = resena.denuncias.single()
        assertEquals("Sin motivo", motivoDe(denuncia))
        assertEquals("spam", motivoDe(denuncia.copy(motivo = "spam")))
        assertEquals("06/03 18:30", fechaDenuncia(denuncia))
    }

    @Test
    fun `recorta como truncatechars`() {
        assertEquals("hola", recortar("hola", 4))
        assertEquals("hol…", recortar("holas", 4))
        // Un emoji cuenta como un solo carácter y no se parte.
        assertEquals("😀😀", recortar("😀😀", 2))
        assertEquals("😀…", recortar("😀😀😀", 2))
    }

    @Test
    fun `posicion de las respuestas en la lista`() {
        assertEquals(4, indiceRespuestas(datos))
        // Sin publicaciones se muestra el aviso, que ocupa un lugar.
        assertEquals(4, indiceRespuestas(datos.copy(publicaciones = emptyList())))
        assertEquals(6, indiceRespuestas(datos.copy(publicaciones = listOf(resena, consulta), paginas = 2)))
    }

    @Test
    fun `cada tarjeta abre su filtro`() {
        assertEquals(
            listOf("pendientes", "denunciadas", null, "ocultas"),
            tarjetasModeracion(datos.resumen).map { filtroDe(it.tipo) },
        )
    }
}
