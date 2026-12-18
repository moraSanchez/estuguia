package ar.com.estuguia.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

/** `GET admin/resumen/` (schema `ResumenPanel`): los contadores del panel del equipo. */
@Serializable
data class ResumenPanel(
    val catalogo: ResumenCatalogo,
    val alertas: ResumenAlertas,
    val moderacion: ResumenModeracion,
)

@Serializable
data class ResumenCatalogo(
    val borradores: Int,
    val publicadas: Int,
    /** Borradores sin área, título o duración. */
    val incompletas: Int,
    @SerialName("listas_para_publicar") val listasParaPublicar: Int,
)

@Serializable
data class ResumenAlertas(
    val abiertas: Int,
    /** De las abiertas, las de prioridad alta. */
    val altas: Int,
)

@Serializable
data class ResumenModeracion(
    val pendientes: Int,
    val denunciadas: Int,
    val ocultas: Int,
    val respuestas: Int,
    @SerialName("por_revisar") val porRevisar: Int,
)

/** `GET admin/moderacion/` (schema `Moderacion`): la pestaña Moderación completa. */
@Serializable
data class Moderacion(
    val resumen: ResumenModeracion,
    /** Para el contador de la pestaña Monitoreo. */
    val alertas: ResumenAlertas = ResumenAlertas(abiertas = 0, altas = 0),
    /** El que aplicó el servidor. */
    val filtro: String,
    val filtros: List<FiltroPanel>,
    val pagina: Int,
    val paginas: Int,
    val publicaciones: List<PublicacionModeracion>,
    val respuestas: List<RespuestaModeracion>,
)

@Serializable
data class FiltroPanel(
    val valor: String,
    val etiqueta: String,
    /** Null en «Publicadas» y «Rechazadas», como la web. */
    val cantidad: Int? = null,
)

@Serializable
data class PublicacionModeracion(
    val id: Int,
    val titulo: String,
    val texto: String,
    /** Alias público («Lucía M.»). */
    val autor: String,
    @SerialName("autor_email") val autorEmail: String,
    @SerialName("relacion_nombre") val relacionNombre: String,
    @SerialName("creada_en") val creadaEn: String,
    @SerialName("tipo_nombre") val tipoNombre: String,
    @SerialName("categoria_nombre") val categoriaNombre: String = "",
    /** `pendiente`, `publicada`, `rechazada` u `oculta`. */
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    val instituto: String? = null,
    val puntaje: Int? = null,
    @SerialName("moderada_por") val moderadaPor: String? = null,
    /** Solo las que falta revisar. */
    val denuncias: List<DenunciaPendiente> = emptyList(),
    /** Los botones que corresponden, en orden (los decide el servidor). */
    val acciones: List<String>,
)

@Serializable
data class DenunciaPendiente(
    val id: Int,
    val motivo: String = "",
    @SerialName("creada_en") val creadaEn: String,
)

@Serializable
data class RespuestaModeracion(
    val id: Int,
    @SerialName("publicacion_titulo") val publicacionTitulo: String,
    val texto: String,
    val autor: String,
    @SerialName("autor_email") val autorEmail: String,
    @SerialName("relacion_nombre") val relacionNombre: String,
    @SerialName("creada_en") val creadaEn: String,
    /** `publicada` (botón «Desestimar denuncias») o `pendiente` (oculta por el umbral; «Publicar»). */
    val estado: String = ESTADO_PENDIENTE,
    @SerialName("estado_nombre") val estadoNombre: String = "",
    /** Solo las denuncias que falta revisar. */
    val denuncias: List<DenunciaPendiente> = emptyList(),
) {
    val publicada: Boolean get() = estado == ESTADO_PUBLICADA

    companion object {
        const val ESTADO_PUBLICADA = "publicada"
        const val ESTADO_PENDIENTE = "pendiente"
    }
}

@Serializable
data class AccionModeracionRequest(val accion: String)

/** El mensaje de confirmación, el mismo que muestra la web. */
@Serializable
data class ModeracionHecha(val mensaje: String)

/** `GET admin/catalogo/` (schema `RevisionCatalogo`): la pestaña Catálogo completa. */
@Serializable
data class RevisionCatalogo(
    val resumen: ResumenCatalogo,
    val alertas: ResumenAlertas,
    @SerialName("moderacion_por_revisar") val moderacionPorRevisar: Int,
    val estados: List<FiltroPanel>,
    val ordenes: List<Opcion>,
    /** El que aplicó el servidor. */
    val orden: String,
    val pagina: Int,
    val paginas: Int,
    /** La cuenta tiene permiso para agregar carreras. */
    @SerialName("puede_crear") val puedeCrear: Boolean = false,
    val carreras: List<CarreraRevision>,
)

@Serializable
data class CarreraRevision(
    val id: Int,
    val nombre: String,
    /** Vacío si falta. */
    val titulo: String,
    val instituto: String,
    /** URL o nombre del documento. */
    val fuente: String,
    /** `borrador` o `publicada`. */
    val estado: String,
    /** Datos que faltan para publicarla. */
    val faltan: List<String>,
    /** El botón de la fila: `publicar`, `completar` o `revisar` (lo decide el servidor). */
    val accion: String,
)

@Serializable
data class PublicarCarrerasRequest(val carreras: List<Int>)

/** Uno o más mensajes, los mismos que muestra la web. */
@Serializable
data class PublicacionCarreras(val mensajes: List<MensajePanel>)

@Serializable
data class MensajePanel(
    /** `exito` o `aviso`. */
    val nivel: String,
    val texto: String,
)

/** `GET admin/monitoreo/` (schema `Monitoreo`): las tarjetas y la bandeja de alertas. */
@Serializable
data class Monitoreo(
    val resumen: ResumenAlertas,
    val fuentes: ResumenFuentes,
    /** La última, o null si nunca hubo. */
    val corrida: CorridaMonitoreo? = null,
    @SerialName("moderacion_por_revisar") val moderacionPorRevisar: Int,
    /** El que aplicó el servidor. */
    val filtro: String,
    val filtros: List<Opcion>,
    val pagina: Int,
    val paginas: Int,
    val alertas: List<AlertaCambio>,
)

@Serializable
data class ResumenFuentes(
    val total: Int,
    val activas: Int,
    @SerialName("con_error") val conError: Int,
    /** Pausadas o excluidas. */
    val pausadas: Int,
)

@Serializable
data class CorridaMonitoreo(
    @SerialName("iniciada_en") val iniciadaEn: String,
    /** `comando` (revisión automática) o `panel`. */
    val origen: String,
    @SerialName("lanzada_por") val lanzadaPor: String? = null,
    @SerialName("fuentes_revisadas") val fuentesRevisadas: Int,
    val cambios: Int,
    val errores: Int,
)

@Serializable
data class AlertaCambio(
    val id: Int,
    @SerialName("instituto_id") val institutoId: Int,
    val instituto: String,
    val url: String,
    @SerialName("detectada_en") val detectadaEn: String,
    /** `alta`, `media` o `baja`. */
    val prioridad: String,
    @SerialName("prioridad_nombre") val prioridadNombre: String,
    /** `pendiente`, `error_fuente`, `revisada` o `descartada`. */
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    /** Si todavía se puede revisar o descartar. */
    val abierta: Boolean,
    val lineas: List<LineaCambio>,
    /** Vacío si no está descartada. */
    @SerialName("motivo_descarte") val motivoDescarte: String = "",
    @SerialName("cerrada_por") val cerradaPor: String? = null,
)

/** Una línea del extracto: `agregada`, `quitada` o `nota`. */
@Serializable
data class LineaCambio(val tipo: String, val texto: String)

/** `GET admin/monitoreo/fuentes/` (schema `FuentesMonitoreo`): los sitios vigilados. */
@Serializable
data class FuentesMonitoreo(
    /** El que aplicó el servidor; vacío si son todas. */
    val estado: String,
    val estados: List<Opcion>,
    val pagina: Int,
    val paginas: Int,
    val fuentes: List<FuenteMonitoreo>,
)

@Serializable
data class FuenteMonitoreo(
    val id: Int,
    val instituto: String,
    val url: String,
    /** `activo`, `pausado`, `con_error` o `excluido`. */
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    @SerialName("alertas_abiertas") val alertasAbiertas: Int,
    @SerialName("ultimo_chequeo") val ultimoChequeo: String? = null,
    @SerialName("ultimo_cambio") val ultimoCambio: String? = null,
    @SerialName("fallos_consecutivos") val fallosConsecutivos: Int,
    /** Vacío si no falló. */
    @SerialName("ultimo_error") val ultimoError: String = "",
    @SerialName("se_puede_chequear") val sePuedeChequear: Boolean,
)

/** `accion`: `revisar` o `descartar` (con motivo). */
@Serializable
data class CerrarAlertaRequest(val accion: String, val motivo: String = "")

/** `GET admin/carreras/opciones/` (schema `OpcionesEditor`): las listas del editor. */
@Serializable
data class OpcionesEditor(
    val areas: List<OpcionId>,
    val fuentes: List<OpcionId>,
    @SerialName("tipos_fuente") val tiposFuente: List<Opcion>,
    val modalidades: List<Opcion>,
    /** Para una carrera nueva. */
    val institutos: List<OpcionId>,
)

@Serializable
data class OpcionId(val id: Int, val etiqueta: String)

/** `GET admin/carreras/{id}/` (schema `CarreraEditor`). */
@Serializable
data class CarreraEditor(
    val id: Int,
    val instituto: String,
    val nombre: String,
    /** Vacío si falta. */
    val titulo: String,
    val area: Int? = null,
    /** Decimal como texto: `"2.5"`. */
    @SerialName("duracion_anios") val duracionAnios: String? = null,
    val requisitos: String,
    val fuente: FuenteEditor,
    /** `borrador`, `publicada` o `dada_de_baja`. */
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    @SerialName("verificado_en") val verificadoEn: String? = null,
    /** Datos que faltan para publicarla. */
    val faltan: List<String>,
    /** Las del instituto: las únicas que se pueden elegir. */
    val sedes: List<OpcionId>,
    val ofertas: List<OfertaEditor>,
    val periodos: List<PeriodoEditor>,
)

@Serializable
data class OfertaEditor(val id: Int, val sede: Int, val modalidad: String, val turnos: String)

@Serializable
data class PeriodoEditor(
    val id: Int,
    @SerialName("ciclo_lectivo") val cicloLectivo: Int,
    /** `AAAA-MM-DD`. */
    @SerialName("fecha_inicio") val fechaInicio: String,
    @SerialName("fecha_fin") val fechaFin: String,
)

@Serializable
data class FuenteEditor(
    val id: Int,
    val etiqueta: String,
    @SerialName("url_o_documento") val urlODocumento: String,
)

/** Respuesta de guardar, publicar y dar de baja, con el mensaje de la web. */
@Serializable
data class CarreraGuardada(val mensaje: String, val carrera: CarreraEditor)

/**
 * `GET admin/leads/` (schema `LeadsPanel`): las solicitudes de información.
 * Nunca trae el texto de los mensajes.
 */
@Serializable
data class LeadsPanel(
    /** Con los filtros aplicados. */
    val total: Int,
    /** El que se aplicó; vacío si son todas. */
    val estado: String,
    val estados: List<Opcion>,
    val orden: String,
    val ordenes: List<Opcion>,
    val pagina: Int,
    val paginas: Int,
    val leads: List<LeadPanel>,
)

@Serializable
data class LeadPanel(
    val id: Int,
    /** `null`, igual que el correo, si revocó su consentimiento. */
    val estudiante: String? = null,
    val email: String? = null,
    val carrera: String,
    val instituto: String,
    /** Ver `EstadoLead`. */
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    @SerialName("consentimiento_en") val consentimientoEn: String,
    @SerialName("cantidad_mensajes") val cantidadMensajes: Int,
    @SerialName("ultima_actividad") val ultimaActividad: String,
    /** «3 h 20 min»; `null` si el instituto no respondió. */
    @SerialName("primera_respuesta") val primeraRespuesta: String? = null,
    @SerialName("se_puede_reenviar") val sePuedeReenviar: Boolean,
)

/** `GET admin/leads/{id}/` (schema `LeadDetalle`): solo metadatos. */
@Serializable
data class LeadDetalle(
    val id: Int,
    val estudiante: String? = null,
    val email: String? = null,
    val carrera: String,
    @SerialName("carrera_id") val carreraId: Int,
    val instituto: String,
    @SerialName("instituto_id") val institutoId: Int,
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    @SerialName("consentimiento_en") val consentimientoEn: String,
    @SerialName("cantidad_mensajes") val cantidadMensajes: Int,
    @SerialName("cantidad_estudiante") val cantidadEstudiante: Int,
    @SerialName("cantidad_instituto") val cantidadInstituto: Int,
    @SerialName("primera_respuesta") val primeraRespuesta: String? = null,
    @SerialName("visto_en") val vistoEn: String? = null,
    @SerialName("cerrado_en") val cerradoEn: String? = null,
    @SerialName("revocado_en") val revocadoEn: String? = null,
    @SerialName("enlace_vence_en") val enlaceVenceEn: String? = null,
    @SerialName("enlace_vencido") val enlaceVencido: Boolean,
    /** «2 semanas, 3 días»; vacío si venció o no vence. */
    @SerialName("enlace_vence_en_texto") val enlaceVenceEnTexto: String,
    /** Del más viejo al más nuevo. */
    val eventos: List<EventoLead>,
)

@Serializable
data class EventoLead(
    val fecha: String,
    /** `estudiante`, `instituto` o `sistema`. */
    val actor: String,
    val accion: String,
    val detalles: List<String>,
    /** `ok`, `mensaje`, `neutro` o `alerta`. */
    val tipo: String,
)

@Serializable
data class ReenviarLeadsRequest(val leads: List<Int>)

/** Lo común a las listas de institutos y de convenios. */
interface PaginaRegistros {
    /** Con los filtros aplicados. */
    val total: Int
    val orden: String
    val ordenes: List<Opcion>
    val pagina: Int
    val paginas: Int

    /** La cuenta tiene permiso para agregar. */
    val puedeCrear: Boolean
}

/** `GET admin/institutos/` (schema `InstitutosPanel`). */
@Serializable
data class InstitutosPanel(
    override val total: Int,
    override val orden: String,
    override val ordenes: List<Opcion>,
    override val pagina: Int,
    override val paginas: Int,
    @SerialName("puede_crear") override val puedeCrear: Boolean,
    val gestiones: List<Opcion>,
    val institutos: List<InstitutoPanel>,
) : PaginaRegistros

@Serializable
data class InstitutoPanel(
    val id: Int,
    val nombre: String,
    /** Vacío si falta. */
    val cue: String,
    val gestion: String,
    @SerialName("gestion_nombre") val gestionNombre: String,
    @SerialName("convenio_activo") val convenioActivo: Boolean,
    @SerialName("verificado_en") val verificadoEn: String? = null,
    @SerialName("cantidad_sedes") val cantidadSedes: Int,
)

/** `GET admin/institutos/{id}/` (schema `InstitutoEditor`). */
@Serializable
data class InstitutoEditor(
    val id: Int,
    val nombre: String,
    val cue: String,
    val gestion: String,
    @SerialName("sitio_web") val sitioWeb: String,
    @SerialName("email_contacto") val emailContacto: String,
    val telefono: String,
    /** Red → URL. */
    @SerialName("redes_sociales") val redesSociales: JsonObject,
    @SerialName("convenio_activo") val convenioActivo: Boolean,
    @SerialName("verificado_en") val verificadoEn: String? = null,
    val sedes: List<SedeInstituto>,
    @SerialName("puede_editar") val puedeEditar: Boolean,
)

@Serializable
data class SedeInstituto(
    val id: Int,
    val direccion: String,
    val localidad: Int,
    /** Decimal como texto, igual que [lng]. */
    val lat: String? = null,
    val lng: String? = null,
    val cueanexo: String? = null,
    /** Las carreras que se dictan ahí. */
    @SerialName("cantidad_carreras") val cantidadCarreras: Int,
)

@Serializable
data class OpcionesInstituto(
    val gestiones: List<Opcion>,
    val localidades: List<OpcionId>,
    val fuentes: List<OpcionId>,
    @SerialName("tipos_fuente") val tiposFuente: List<Opcion>,
)

@Serializable
data class InstitutoGuardado(val mensaje: String, val instituto: InstitutoEditor)

/** `GET admin/convenios/` (schema `ConveniosPanel`). */
@Serializable
data class ConveniosPanel(
    override val total: Int,
    override val orden: String,
    override val ordenes: List<Opcion>,
    override val pagina: Int,
    override val paginas: Int,
    @SerialName("puede_crear") override val puedeCrear: Boolean,
    val tipos: List<Opcion>,
    val estados: List<Opcion>,
    val planes: List<Opcion>,
    @SerialName("estados_suscripcion") val estadosSuscripcion: List<Opcion>,
    val convenios: List<ConvenioPanel>,
) : PaginaRegistros

@Serializable
data class ConvenioPanel(
    val id: Int,
    @SerialName("instituto_nombre") val institutoNombre: String,
    @SerialName("tipo_nombre") val tipoNombre: String,
    /** `AAAA-MM-DD`. */
    @SerialName("fecha_inicio") val fechaInicio: String,
    /** `vigente`, `vencido` o `rescindido`. */
    val estado: String,
    @SerialName("estado_nombre") val estadoNombre: String,
    @SerialName("plan_nombre") val planNombre: String,
    @SerialName("estado_suscripcion_nombre") val estadoSuscripcionNombre: String,
    @SerialName("suscripcion_vence") val suscripcionVence: String? = null,
)

/** `GET admin/convenios/{id}/` (schema `ConvenioEditor`). */
@Serializable
data class ConvenioEditor(
    val id: Int,
    val instituto: Int,
    @SerialName("instituto_nombre") val institutoNombre: String,
    val tipo: String,
    @SerialName("tipo_nombre") val tipoNombre: String,
    @SerialName("email_contacto") val emailContacto: String,
    @SerialName("fecha_inicio") val fechaInicio: String,
    val estado: String,
    val plan: String,
    @SerialName("estado_suscripcion") val estadoSuscripcion: String,
    @SerialName("suscripcion_inicio") val suscripcionInicio: String? = null,
    @SerialName("suscripcion_vence") val suscripcionVence: String? = null,
    @SerialName("cancelar_al_vencer") val cancelarAlVencer: Boolean,
    @SerialName("cancelacion_solicitada_en") val cancelacionSolicitadaEn: String? = null,
    /** Pagos con Mercado Pago registrados. */
    val pagos: Int,
    @SerialName("pagos_aprobados") val pagosAprobados: Int,
    @SerialName("puede_editar") val puedeEditar: Boolean,
)

@Serializable
data class OpcionesConvenio(
    val institutos: List<OpcionId>,
    val tipos: List<Opcion>,
    val estados: List<Opcion>,
    val planes: List<Opcion>,
    @SerialName("estados_suscripcion") val estadosSuscripcion: List<Opcion>,
)

@Serializable
data class ConvenioGuardado(val mensaje: String, val convenio: ConvenioEditor)
