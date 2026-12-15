package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.api.UrlsWeb
import ar.com.estuguia.data.model.PublicacionCarreras
import ar.com.estuguia.data.model.RevisionCatalogo
import ar.com.estuguia.ui.componentes.TipoMensaje
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class CatalogoReglasTest {

    private val json = Json { ignoreUnknownKeys = true }

    private val datos = json.decodeFromString<RevisionCatalogo>(
        """
        {"resumen": {"borradores": 2, "publicadas": 1, "incompletas": 1, "listas_para_publicar": 1},
         "alertas": {"abiertas": 0, "altas": 0}, "moderacion_por_revisar": 4,
         "estados": [{"valor": "", "etiqueta": "Todas", "cantidad": 3}],
         "ordenes": [{"valor": "recientes", "etiqueta": "Más recientes"}],
         "orden": "recientes", "pagina": 1, "paginas": 1,
         "carreras": [
           {"id": 1, "nombre": "Diseño", "titulo": "Diseñador/a", "instituto": "Da Vinci",
            "fuente": "https://www.ejemplo.edu.ar/carreras/diseno-grafico", "estado": "borrador",
            "faltan": [], "accion": "publicar"},
           {"id": 2, "nombre": "Moda", "titulo": "", "instituto": "Da Vinci", "fuente": "Folleto 2027",
            "estado": "borrador", "faltan": ["área", "título"], "accion": "completar"},
           {"id": 3, "nombre": "Cine", "titulo": "Cineasta", "instituto": "Da Vinci",
            "fuente": "http://corta.ar", "estado": "publicada", "faltan": [], "accion": "revisar"}]}
        """,
    )

    @Test
    fun `solo se seleccionan los borradores completos`() {
        assertEquals(setOf(1), seleccionables(datos.carreras))
        assertEquals(listOf("Publicar", "Completar datos", "Revisar"), datos.carreras.map { accionDe(it).etiqueta })
    }

    @Test
    fun `una accion desconocida no permite publicar`() =
        assertEquals(AccionCarrera.Revisar, accionDe(datos.carreras[0].copy(accion = "otra")))

    @Test
    fun `estado y datos como en la tabla de la web`() {
        assertEquals(listOf("Borrador", "Borrador", "Publicada"), datos.carreras.map(::textoEstado))
        assertEquals(listOf("Completa", "Falta área, título", "Completa"), datos.carreras.map(::textoDatos))
    }

    @Test
    fun `la fuente va sin esquema y recortada a 32`() {
        assertEquals(
            listOf("www.ejemplo.edu.ar/carreras/dis…", "Folleto 2027", "corta.ar"),
            datos.carreras.map { textoFuente(it.fuente) },
        )
        assertEquals(listOf(true, false, true), datos.carreras.map { fuenteEsEnlace(it.fuente) })
    }

    @Test
    fun `contador de seleccion`() = assertEquals(
        listOf("0 seleccionadas", "1 seleccionada", "2 seleccionadas"), listOf(0, 1, 2).map(::textoSeleccion),
    )

    @Test
    fun `las tarjetas abren los mismos filtros que la web`() {
        assertEquals(FiltrosCatalogo(estado = "borrador"), filtrosDe(TipoTarjeta.Borradores))
        assertEquals(FiltrosCatalogo(estado = "publicada"), filtrosDe(TipoTarjeta.Publicadas))
        assertEquals(FiltrosCatalogo(estado = "borrador", incompletas = true), filtrosDe(TipoTarjeta.Incompletas))
        assertNull(filtrosDe(TipoTarjeta.Alertas))
    }

    @Test
    fun `mensajes de la publicacion`() {
        val hecha = json.decodeFromString<PublicacionCarreras>(
            """{"mensajes": [{"nivel": "exito", "texto": "a"}, {"nivel": "aviso", "texto": "b"}]}""",
        )
        assertEquals(listOf(TipoMensaje.Exito, TipoMensaje.Aviso), hecha.mensajes.map(::tipoDe))
    }

    @Test
    fun `el editor se abre en la web`() = assertEquals(
        "http://127.0.0.1:8000/panel/carreras/12/",
        UrlsWeb.editorCarrera(12, "http://127.0.0.1:8000/api/v1/"),
    )
}
