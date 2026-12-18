package ar.com.estuguia.ui.screens.comunidad

import ar.com.estuguia.data.model.AdjuntoPublicacion
import ar.com.estuguia.data.model.CarreraConsulta
import ar.com.estuguia.data.model.InstitutoResena
import ar.com.estuguia.data.model.OpcionesComunidad
import ar.com.estuguia.data.model.Publicacion
import ar.com.estuguia.data.model.RespuestaComunidad
import ar.com.estuguia.data.repository.ADJUNTO_MUY_PESADO
import ar.com.estuguia.data.repository.ADJUNTO_NO_ADMITIDO
import ar.com.estuguia.data.repository.TAMANIO_MAXIMO_ADJUNTO
import ar.com.estuguia.data.repository.errorAdjunto
import ar.com.estuguia.data.repository.nombreConExtension
import ar.com.estuguia.data.repository.rutaAdjunto
import ar.com.estuguia.data.repository.rutaFotoAutor
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ComunidadReglasTest {

    private fun publicacion(
        estado: String = Publicacion.ESTADO_PUBLICADA,
        esPropia: Boolean = false,
        votada: Boolean = false,
        votos: Int = 3,
    ) = Publicacion(
        id = 1,
        tipo = Publicacion.TIPO_CONSULTA,
        categoria = "cursada",
        categoriaNombre = "Cursada",
        relacion = "aspirante",
        relacionNombre = "Aspirante",
        autor = "Luna P.",
        titulo = "¿Hay turno noche?",
        texto = "Quiero saber si se puede cursar de noche.",
        estado = estado,
        creadaEn = "2026-12-01T10:00:00-03:00",
        cantidadVotos = votos,
        votada = votada,
        esPropia = esPropia,
    )

    private val valida = FormularioPublicacion(
        categoria = "cursada",
        titulo = "¿Hay turno noche?",
        texto = "Quiero saber si se puede cursar de noche.",
        normas = true,
    )

    @Test
    fun consultaCompletaNoTieneErrores() = assertTrue(validarPublicacion(valida).isEmpty())

    @Test
    fun requeridosComoDjango() {
        val errores = validarPublicacion(FormularioPublicacion())
        assertEquals(CAMPO_REQUERIDO, errores[CAMPO_TITULO])
        assertEquals(CAMPO_REQUERIDO, errores[CAMPO_TEXTO])
        assertEquals(CAMPO_REQUERIDO, errores[CAMPO_NORMAS])
        // La categoría la valida el servicio, después del formulario.
        assertNull(errores[CAMPO_CATEGORIA])
    }

    @Test
    fun detalleMuyCorto() = assertEquals(
        "Asegúrese de que este valor tenga como mínimo 20 caracteres (tiene 5).",
        validarPublicacion(valida.copy(texto = "corto"), minimo = 20)[CAMPO_TEXTO],
    )

    @Test
    fun detalleCortoSePublicaConElMinimoActual() =
        assertNull(validarPublicacion(valida.copy(texto = "Sí"))[CAMPO_TEXTO])

    @Test
    fun consultaSinCategoria() =
        assertEquals(mapOf(CAMPO_CATEGORIA to ELEGI_CATEGORIA), validarPublicacion(valida.copy(categoria = "")))

    @Test
    fun resenaPideInstitutoYPuntaje() {
        val resena = valida.copy(tipo = Publicacion.TIPO_RESENA, categoria = "")
        assertEquals(
            mapOf(CAMPO_INSTITUTO to ELEGI_INSTITUTO, CAMPO_PUNTAJE to ELEGI_PUNTAJE),
            validarPublicacion(resena),
        )
        val completa = resena.copy(instituto = InstitutoResena(4, "ISFD 41"), puntaje = 5)
        assertTrue(validarPublicacion(completa).isEmpty())
    }

    @Test
    fun loQueSeEnviaSegunElTipo() {
        val consulta = valida.copy(instituto = InstitutoResena(4, "ISFD 41"), puntaje = 5).aEnviar()
        assertEquals("cursada", consulta.categoria)
        assertNull(consulta.institutoId)
        assertNull(consulta.puntaje)
        val resena = valida.copy(tipo = Publicacion.TIPO_RESENA, instituto = InstitutoResena(4, "ISFD 41"), puntaje = 5).aEnviar()
        assertEquals("", resena.categoria)
        assertEquals(4, resena.institutoId)
        assertEquals(5, resena.puntaje)
    }

    @Test
    fun tituloDelFormulario() {
        assertEquals("Crear consulta", tituloFormulario(Publicacion.TIPO_CONSULTA))
        assertEquals("Escribir reseña", tituloFormulario(Publicacion.TIPO_RESENA))
    }

    @Test
    fun cantidadDeRespuestas() {
        assertEquals("0 respuestas", textoRespuestas(0))
        assertEquals("1 respuesta", textoRespuestas(1))
        assertEquals("4 respuestas", textoRespuestas(4))
    }

    @Test
    fun paginasDeDiez() {
        assertEquals(1, paginasDe(0))
        assertEquals(1, paginasDe(10))
        assertEquals(2, paginasDe(11))
    }

    @Test
    fun votoInmediato() {
        val votada = conVotoAlternado(publicacion())
        assertTrue(votada.votada)
        assertEquals(4, votada.cantidadVotos)
        val quitada = conVotoAlternado(votada)
        assertFalse(quitada.votada)
        assertEquals(3, quitada.cantidadVotos)
    }

    @Test
    fun soloLoPublicadoSeVotaYResponde() {
        assertTrue(puedeInteractuar(publicacion()))
        assertFalse(puedeInteractuar(publicacion(estado = Publicacion.ESTADO_PENDIENTE)))
    }

    @Test
    fun cuandoSeVeDenunciar() {
        assertTrue(puedeDenunciar(publicacion(), logueada = true))
        assertFalse(puedeDenunciar(publicacion(), logueada = false))
        assertFalse(puedeDenunciar(publicacion(esPropia = true), logueada = true))
        assertFalse(puedeDenunciar(publicacion(estado = Publicacion.ESTADO_PENDIENTE), logueada = true))
    }

    @Test
    fun etiquetaDeTemaSinEspacios() = assertEquals("#Trabajaryestudiar", etiquetaTema("Trabajar y estudiar"))

    @Test
    fun filtroDeInstitutosSinTildes() {
        val institutos = listOf(
            InstitutoResena(1, "Instituto de Enfermería Cruz Roja"),
            InstitutoResena(2, "ISFD N° 41"),
            InstitutoResena(3, "Escuela de Diseño"),
        )
        assertEquals(listOf(1), filtrarInstitutos(institutos, "enfermeria").map { it.id })
        assertEquals(listOf(3), filtrarInstitutos(institutos, "DISEÑO escuela").map { it.id })
        assertEquals(3, filtrarInstitutos(institutos, "  ").size)
        assertTrue(filtrarInstitutos(institutos, "medicina").isEmpty())
    }

    @Test
    fun leeUnaPublicacionDeLaApi() {
        val json = """
            {"id": 7, "tipo": "resena", "categoria": "", "categoria_nombre": "",
             "relacion": "egresado", "relacion_nombre": "Egresado/a", "autor": "Sol M.",
             "titulo": "Muy buena", "texto": "Me encantó la cursada del lugar.",
             "autor_foto": "https://estuguia.ar/api/v1/comunidad/autores/9/foto/?v=3",
             "instituto": {"id": 4, "nombre": "ISFD 41"}, "puntaje": 5,
             "estado": "publicada", "creada_en": "2026-12-01T10:00:00-03:00",
             "cantidad_votos": 2, "votada": true, "es_propia": false,
             "respuestas": [{"id": 1, "autor": "Luna", "autor_foto": null, "relacion": "aspirante",
               "relacion_nombre": "Aspirante", "texto": "Gracias!", "estado": "pendiente",
               "creada_en": "2026-12-02T10:00:00-03:00"}]}
        """.trimIndent()
        val leida = Json { ignoreUnknownKeys = true }.decodeFromString(Publicacion.serializer(), json)
        assertTrue(leida.esResena)
        assertEquals(InstitutoResena(4, "ISFD 41"), leida.instituto)
        assertEquals("pendiente", leida.respuestas.single().estado)
        assertEquals("https://estuguia.ar/api/v1/comunidad/autores/9/foto/?v=3", leida.autorFoto)
        assertNull(leida.respuestas.single().autorFoto)
    }

    @Test
    fun motivosDeDenunciaComoElSitio() = assertEquals(
        listOf(
            "Datos personales de terceros",
            "Insultos o agresión",
            "Publicidad / Spam",
            "Información falsa o fuera de tema",
        ),
        MOTIVOS_DENUNCIA,
    )

    @Test
    fun inicialesDelAlias() {
        assertEquals("LM", inicialesAutor("Lucía M."))
        assertEquals("S", inicialesAutor("Sol"))
        assertEquals("U", inicialesAutor("Usuario/a"))
    }

    @Test
    fun fotoDelAutorSiempreContraLaApi() {
        assertEquals(
            "/api/v1/comunidad/autores/9/foto/?v=3",
            rutaFotoAutor("http://estuguia.ar/api/v1/comunidad/autores/9/foto/?v=3"),
        )
        assertEquals("/api/v1/comunidad/autores/9/foto/", rutaFotoAutor("/api/v1/comunidad/autores/9/foto/"))
        assertNull(rutaFotoAutor("https://otro.com/robar-token"))
        assertNull(rutaFotoAutor("no es una url"))
    }

    // --- Tanda B ------------------------------------------------------------

    private fun respuesta(esPropia: Boolean = false, yaDenunciada: Boolean = false) = RespuestaComunidad(
        id = 7,
        autor = "Lucía M.",
        relacion = "estudiante",
        relacionNombre = "Estudiante",
        texto = "Sí, hay turno noche.",
        estado = Publicacion.ESTADO_PUBLICADA,
        creadaEn = "2026-12-01T11:00:00-03:00",
        esPropia = esPropia,
        yaDenunciada = yaDenunciada,
    )

    private val utn = InstitutoResena(1, "Instituto Uno")
    private val dos = InstitutoResena(2, "Instituto Dos")
    private val opciones = OpcionesComunidad(
        categorias = emptyList(),
        categoriasConsulta = emptyList(),
        ordenes = emptyList(),
        tipos = emptyList(),
        relaciones = emptyList(),
        institutos = listOf(utn),
        institutosConsulta = listOf(utn, dos),
        carrerasConsulta = listOf(CarreraConsulta(10, "Enfermería", 1), CarreraConsulta(20, "Programación", 2)),
        temasPopulares = emptyList(),
    )

    @Test
    fun menuDeUnaPublicacionAjena() {
        assertEquals(
            listOf(OpcionMenu.Guardar, OpcionMenu.Denunciar),
            opcionesPublicacion(publicacion(), logueada = true),
        )
        assertEquals(
            listOf(OpcionMenu.QuitarGuardada, OpcionMenu.YaDenunciada),
            opcionesPublicacion(publicacion().copy(guardada = true, yaDenunciada = true), logueada = true),
        )
    }

    @Test
    fun menuDeUnaPublicacionPropiaYSinSesion() {
        assertEquals(
            listOf(OpcionMenu.Guardar, OpcionMenu.Editar, OpcionMenu.Eliminar),
            opcionesPublicacion(publicacion(esPropia = true), logueada = true),
        )
        // Sin sesión no se guarda; «Denunciar» lleva a ingresar.
        assertEquals(listOf(OpcionMenu.Denunciar), opcionesPublicacion(publicacion(), logueada = false))
    }

    @Test
    fun menuDeUnaRespuesta() {
        assertEquals(listOf(OpcionMenu.Editar, OpcionMenu.Eliminar), opcionesRespuesta(respuesta(esPropia = true), true))
        assertEquals(listOf(OpcionMenu.YaDenunciada), opcionesRespuesta(respuesta(yaDenunciada = true), true))
        assertEquals(listOf(OpcionMenu.Denunciar), opcionesRespuesta(respuesta(), true))
    }

    @Test
    fun denunciaDeUnaRespuestaNombraASuAutora() {
        val denuncia = denunciaDe(publicacion(), respuesta())
        assertEquals("Denunciar respuesta", denuncia.encabezado)
        assertEquals("la respuesta de Lucía M.", denuncia.denunciado)
        assertEquals(7, denuncia.respuestaId)
        assertNull(denunciaDe(publicacion()).respuestaId)
    }

    @Test
    fun laCarreraSeEligeEntreLasDelInstituto() {
        assertEquals(listOf(10), carrerasDe(utn, opciones).map { it.id })
        assertTrue(carrerasDe(null, opciones).isEmpty())
        val conCarrera = valida.copy(instituto = utn, carrera = CarreraConsulta(10, "Enfermería", 1))
        // Otro instituto descarta la carrera; el mismo la conserva.
        assertNull(conInstituto(conCarrera, dos).carrera)
        assertEquals(10, conInstituto(conCarrera, utn).carrera?.id)
    }

    @Test
    fun alPasarAResenaSeConservaElInstitutoSiSePuedeResenar() {
        val consulta = valida.copy(instituto = dos, carrera = CarreraConsulta(20, "Programación", 2))
        val resena = conTipo(consulta, Publicacion.TIPO_RESENA, opciones)
        assertNull(resena.instituto)
        assertNull(resena.carrera)
        val conUno = conTipo(valida.copy(instituto = utn), Publicacion.TIPO_RESENA, opciones)
        assertEquals(utn, conUno.instituto)
    }

    @Test
    fun laConsultaMandaInstitutoYCarrera() {
        val enviada = valida.copy(instituto = utn, carrera = CarreraConsulta(10, "Enfermería", 1)).aEnviar()
        assertEquals(1, enviada.institutoId)
        assertEquals(10, enviada.carreraId)
    }

    @Test
    fun adjuntosQueAceptaElServidor() {
        assertEquals("resumen.pdf", nombreConExtension("resumen", "application/pdf"))
        assertEquals("foto.JPG", nombreConExtension("foto.JPG", "image/jpeg"))
        assertNull(errorAdjunto("resumen.pdf", "application/pdf", 1024))
        assertEquals(ADJUNTO_NO_ADMITIDO, errorAdjunto("planilla.xlsx", "application/vnd.ms-excel", 1024))
        assertEquals(ADJUNTO_MUY_PESADO, errorAdjunto("foto.png", "image/png", TAMANIO_MAXIMO_ADJUNTO + 1))
    }

    @Test
    fun elAdjuntoSoloSePideALaApi() {
        assertEquals(
            "/api/v1/comunidad/adjuntos/12/",
            rutaAdjunto("https://estuguia.onrender.com/api/v1/comunidad/adjuntos/12/"),
        )
        assertNull(rutaAdjunto("https://otro.com/api/v1/comunidad/adjuntos/12/../../perfil/"))
        assertNull(rutaAdjunto("/api/v1/perfil/"))
    }

    @Test
    fun edicionQuitaElAdjuntoSoloSinArchivoNuevo() {
        val adjunto = AdjuntoPublicacion(3, "resumen.pdf", "application/pdf", false, "/api/v1/comunidad/adjuntos/3/")
        val edicion = EdicionPublicacionEnCurso.de(publicacion().copy(adjunto = adjunto)).copy(quitarAdjunto = true)
        assertTrue(edicion.aEnviar().quitarAdjunto)
        assertEquals(mapOf(CAMPO_TITULO to CAMPO_REQUERIDO), validarEdicion(edicion.copy(titulo = " ")))
    }

    @Test
    fun publicacionConCarreraAdjuntoYGuardadaSeLee() {
        val json = Json { ignoreUnknownKeys = true; explicitNulls = false }
        val leida = json.decodeFromString<Publicacion>(
            """{"id":5,"tipo":"consulta","relacion":"aspirante","relacion_nombre":"Aspirante","autor":"A.",
            "titulo":"T","texto":"X","estado":"publicada","creada_en":"2026-12-01T10:00:00-03:00",
            "cantidad_votos":0,"guardada":true,"ya_denunciada":true,
            "carrera":{"id":10,"nombre":"Enfermería"},
            "adjunto":{"id":3,"nombre":"r.pdf","tipo_contenido":"application/pdf","es_imagen":false,
            "url":"/api/v1/comunidad/adjuntos/3/"},
            "respuestas":[{"id":1,"autor":"B.","relacion":"estudiante","relacion_nombre":"Estudiante",
            "texto":"Hola","estado":"publicada","creada_en":"2026-12-01T10:00:00-03:00","es_propia":true}]}""",
        )
        assertTrue(leida.guardada)
        assertTrue(leida.yaDenunciada)
        assertEquals("Enfermería", leida.carrera?.nombre)
        assertFalse(leida.adjunto!!.esImagen)
        assertTrue(leida.respuestas.single().esPropia)
    }
}
