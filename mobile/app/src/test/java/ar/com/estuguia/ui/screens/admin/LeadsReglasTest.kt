package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.LeadDetalle
import ar.com.estuguia.data.model.LeadsPanel
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class LeadsReglasTest {

    private val json = Json { ignoreUnknownKeys = true }

    private val lista = json.decodeFromString<LeadsPanel>(
        """
        {"total": 2, "estado": "", "estados": [{"valor": "", "etiqueta": "Todas"}],
         "orden": "recientes", "ordenes": [{"valor": "recientes", "etiqueta": "Más recientes"}],
         "pagina": 1, "paginas": 1,
         "leads": [
           {"id": 4, "estudiante": "Luna", "email": "luna@example.com", "carrera": "Analista",
            "instituto": "Uno", "estado": "error_envio", "estado_nombre": "Error de envío",
            "consentimiento_en": "2027-03-05T12:05:00Z", "cantidad_mensajes": 1,
            "ultima_actividad": "2027-03-05T12:05:00Z", "primera_respuesta": null, "se_puede_reenviar": true},
           {"id": 3, "estudiante": null, "email": null, "carrera": "Diseño", "instituto": "Dos",
            "estado": "revocado", "estado_nombre": "Consentimiento revocado",
            "consentimiento_en": "2027-03-04T12:05:00Z", "cantidad_mensajes": 2,
            "ultima_actividad": "2027-03-04T15:25:00Z", "primera_respuesta": "3 h 20 min",
            "se_puede_reenviar": false}]}
        """,
    )

    private val lead = json.decodeFromString<LeadDetalle>(
        """
        {"id": 4, "estudiante": "Luna", "email": "luna@example.com", "carrera": "Analista", "instituto": "Uno",
         "estado": "enviado", "estado_nombre": "Enviado", "consentimiento_en": "2027-03-05T12:05:00Z",
         "carrera_id": 8, "instituto_id": 9, "cantidad_mensajes": 1, "cantidad_estudiante": 1,
         "cantidad_instituto": 0, "primera_respuesta": null, "visto_en": null, "cerrado_en": null,
         "revocado_en": null, "enlace_vence_en": "2027-06-03T12:05:00Z", "enlace_vencido": false,
         "enlace_vence_en_texto": "2 meses",
         "eventos": [{"fecha": "2027-03-05T12:05:00Z", "actor": "estudiante", "accion": "Consulta inicial enviada",
                      "detalles": ["29 caracteres", "No leído"], "tipo": "mensaje"}]}
        """,
    )

    @Test
    fun `solo se reenvian las que no salieron`() {
        assertEquals(setOf(4), reenviables(lista.leads))
        assertNull(lista.leads.first().primeraRespuesta)
    }

    @Test
    fun `una solicitud revocada no muestra datos de la persona`() = assertEquals(
        listOf("Luna <luna@example.com>", "Datos ocultos (consentimiento revocado)"),
        lista.leads.map(::textoEstudiante),
    )

    @Test
    fun `textos en singular y plural`() {
        assertEquals(listOf("0 solicitudes", "1 solicitud"), listOf(0, 1).map(::textoTotalLeads))
        assertEquals("¿Reenviar 1 solicitud? Se le manda un correo al instituto.", textoConfirmarReenvio(1))
        assertEquals(
            "¿Reenviar 2 solicitudes? Se le manda un correo a cada instituto.",
            textoConfirmarReenvio(2),
        )
        assertEquals("1 mensaje · 1 del estudiante, 0 del instituto", textoMensajes(lead))
    }

    @Test
    fun `hitos de una solicitud recien enviada`() {
        assertEquals(
            listOf(
                HitoLead(
                    "Consentimiento", "5/3/2027", "09:05 · autorizó compartir nombre y correo", TonoHito.Ok,
                ),
                HitoLead(
                    "Primera apertura", "Todavía no", "El instituto no abrió la consulta", TonoHito.Pendiente,
                ),
                HitoLead("Estado / cierre", "Enviado", "Sin cierre ni revocación", TonoHito.Neutro),
                HitoLead("Vencimiento del enlace", "3/6/2027", "Vigente · vence en 2 meses", TonoHito.Neutro),
            ),
            hitosDe(lead),
        )
    }

    @Test
    fun `la revocacion tiene prioridad sobre el cierre`() {
        val cerrado = lead.copy(cerradoEn = "2027-03-06T12:00:00Z")
        assertEquals("Cierre", hitosDe(cerrado)[2].titulo)
        val revocado = cerrado.copy(revocadoEn = "2027-03-07T12:00:00Z", enlaceVencido = true)
        val hito = hitosDe(revocado)[2]
        assertEquals("Consentimiento revocado" to TonoHito.Alerta, hito.titulo to hito.tono)
        assertEquals("Vencido: el enlace del correo ya no muestra datos", hitosDe(revocado)[3].nota)
    }

    @Test
    fun `un lead anterior al hilo no tiene vencimiento`() =
        assertEquals("Sin vencimiento", hitosDe(lead.copy(enlaceVenceEn = null))[3].valor)

    @Test
    fun `los actores se nombran como en la web`() = assertEquals(
        listOf("Instituto", "Estudiante", "Sistema"), listOf("instituto", "estudiante", "sistema").map(::nombreActor),
    )
}
