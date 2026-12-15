package ar.com.estuguia.ui.screens.admin

import ar.com.estuguia.data.model.LeadDetalle
import ar.com.estuguia.data.model.LeadPanel
import ar.com.estuguia.ui.formato.fechaCorta
import ar.com.estuguia.ui.formato.fechaHoraLocal
import java.time.format.DateTimeFormatter

// Textos y reglas de `LeadAdmin` y `admin/interacciones/lead/change_form.html`.

const val ORDEN_LEADS_INICIAL = "recientes"

const val DATOS_OCULTOS = "Datos ocultos"
const val DATOS_OCULTOS_LISTA = "Datos ocultos (consentimiento revocado)"
const val NOTA_DATOS_OCULTOS =
    "La persona revocó su consentimiento (Ley 25.326): no se muestran su nombre ni su correo."

private val HORA: DateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm")

/** Los filtros de la lista de solicitudes. */
data class FiltrosLeads(
    /** Vacío son todas. */
    val estado: String = "",
    val texto: String = "",
    val orden: String = ORDEN_LEADS_INICIAL,
    val pagina: Int = 1,
)

/** Ids de la página que tienen casilla: pendientes o con error de envío. */
fun reenviables(leads: List<LeadPanel>): Set<Int> = leads.filter { it.sePuedeReenviar }.map { it.id }.toSet()

fun textoTotalLeads(total: Int): String = "$total ${if (total == 1) "solicitud" else "solicitudes"}"

/** «Luna <luna@example.com>», o el aviso si revocó su consentimiento. */
fun textoEstudiante(lead: LeadPanel): String =
    if (lead.email == null) DATOS_OCULTOS_LISTA else "${lead.estudiante.orEmpty()} <${lead.email}>"

/** Reenviar manda un correo de verdad: se confirma antes. */
fun textoConfirmarReenvio(cantidad: Int): String =
    if (cantidad == 1) {
        "¿Reenviar 1 solicitud? Se le manda un correo al instituto."
    } else {
        "¿Reenviar $cantidad solicitudes? Se le manda un correo a cada instituto."
    }

/** «3 mensajes · 2 del estudiante, 1 del instituto». */
fun textoMensajes(lead: LeadDetalle): String {
    val mensajes = if (lead.cantidadMensajes == 1) "mensaje" else "mensajes"
    return "${lead.cantidadMensajes} $mensajes · ${lead.cantidadEstudiante} del estudiante, " +
        "${lead.cantidadInstituto} del instituto"
}

fun hora(iso: String?): String = fechaHoraLocal(iso)?.format(HORA).orEmpty()

fun nombreActor(actor: String): String = when (actor) {
    "instituto" -> "Instituto"
    "estudiante" -> "Estudiante"
    else -> "Sistema"
}

enum class TonoHito { Ok, Pendiente, Neutro, Alerta }

data class HitoLead(val titulo: String, val valor: String, val nota: String, val tono: TonoHito)

/** Los cuatro hitos de auditoría, en el orden de la web. */
fun hitosDe(lead: LeadDetalle): List<HitoLead> = listOf(
    HitoLead(
        "Consentimiento",
        fechaCorta(lead.consentimientoEn),
        "${hora(lead.consentimientoEn)} · autorizó compartir nombre y correo",
        TonoHito.Ok,
    ),
    if (lead.vistoEn != null) {
        HitoLead(
            "Primera apertura",
            fechaCorta(lead.vistoEn),
            "${hora(lead.vistoEn)} · el instituto abrió la consulta",
            TonoHito.Ok,
        )
    } else {
        HitoLead("Primera apertura", "Todavía no", "El instituto no abrió la consulta", TonoHito.Pendiente)
    },
    hitoCierre(lead),
    hitoEnlace(lead),
)

private fun hitoCierre(lead: LeadDetalle): HitoLead = when {
    lead.revocadoEn != null -> HitoLead(
        "Consentimiento revocado",
        fechaCorta(lead.revocadoEn),
        "${hora(lead.revocadoEn)} · Ley 25.326: el instituto debe dejar de usar y eliminar los datos",
        TonoHito.Alerta,
    )
    lead.cerradoEn != null -> HitoLead(
        "Cierre",
        fechaCorta(lead.cerradoEn),
        "${hora(lead.cerradoEn)} · el estudiante cerró la consulta",
        TonoHito.Neutro,
    )
    else -> HitoLead("Estado / cierre", lead.estadoNombre, "Sin cierre ni revocación", TonoHito.Neutro)
}

private fun hitoEnlace(lead: LeadDetalle): HitoLead {
    val titulo = "Vencimiento del enlace"
    return when {
        lead.enlaceVenceEn == null ->
            HitoLead(titulo, "Sin vencimiento", "Lead anterior al hilo de mensajes", TonoHito.Neutro)
        lead.enlaceVencido -> HitoLead(
            titulo,
            fechaCorta(lead.enlaceVenceEn),
            "Vencido: el enlace del correo ya no muestra datos",
            TonoHito.Pendiente,
        )
        else -> HitoLead(
            titulo,
            fechaCorta(lead.enlaceVenceEn),
            "Vigente · vence en ${lead.enlaceVenceEnTexto}",
            TonoHito.Neutro,
        )
    }
}
