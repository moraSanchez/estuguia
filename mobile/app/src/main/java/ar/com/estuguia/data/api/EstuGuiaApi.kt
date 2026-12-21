package ar.com.estuguia.data.api

import ar.com.estuguia.data.model.AccionModeracionRequest
import ar.com.estuguia.data.model.AporteEnviado
import ar.com.estuguia.data.model.CambioContrasena
import ar.com.estuguia.data.model.CarreraEditor
import ar.com.estuguia.data.model.CarreraFicha
import ar.com.estuguia.data.model.CarreraGuardada
import ar.com.estuguia.data.model.CarreraLista
import ar.com.estuguia.data.model.CerrarAlertaRequest
import ar.com.estuguia.data.model.ConsultaCerrada
import ar.com.estuguia.data.model.ConsultaDetalle
import ar.com.estuguia.data.model.ConsultaLista
import ar.com.estuguia.data.model.ContrasenaRequest
import ar.com.estuguia.data.model.ConvenioEditor
import ar.com.estuguia.data.model.ConvenioGuardado
import ar.com.estuguia.data.model.ConveniosPanel
import ar.com.estuguia.data.model.Cuestionario
import ar.com.estuguia.data.model.DenunciaComunidad
import ar.com.estuguia.data.model.EdicionPublicacion
import ar.com.estuguia.data.model.EdicionRespuesta
import ar.com.estuguia.data.model.Detalle
import ar.com.estuguia.data.model.EliminarCuentaRequest
import ar.com.estuguia.data.model.EmailRequest
import ar.com.estuguia.data.model.Favorito
import ar.com.estuguia.data.model.FavoritoEstado
import ar.com.estuguia.data.model.FuentesMonitoreo
import ar.com.estuguia.data.model.GoogleRequest
import ar.com.estuguia.data.model.GuardadaComunidad
import ar.com.estuguia.data.model.Inicio
import ar.com.estuguia.data.model.InstitutoEditor
import ar.com.estuguia.data.model.InstitutoFicha
import ar.com.estuguia.data.model.InstitutoGuardado
import ar.com.estuguia.data.model.InstitutosPanel
import ar.com.estuguia.data.model.LeadDetalle
import ar.com.estuguia.data.model.LeadsPanel
import ar.com.estuguia.data.model.LoginRequest
import ar.com.estuguia.data.model.LogoutRequest
import ar.com.estuguia.data.model.MensajeNuevo
import ar.com.estuguia.data.model.MensajePanel
import ar.com.estuguia.data.model.Moderacion
import ar.com.estuguia.data.model.ModeracionHecha
import ar.com.estuguia.data.model.Monitoreo
import ar.com.estuguia.data.model.NotificacionComunidad
import ar.com.estuguia.data.model.NotificacionLeida
import ar.com.estuguia.data.model.NuevaDenuncia
import ar.com.estuguia.data.model.NuevaPublicacion
import ar.com.estuguia.data.model.NuevaRespuesta
import ar.com.estuguia.data.model.OpcionesBuscador
import ar.com.estuguia.data.model.OpcionesComunidad
import ar.com.estuguia.data.model.OpcionesConvenio
import ar.com.estuguia.data.model.OpcionesEditor
import ar.com.estuguia.data.model.OpcionesInstituto
import ar.com.estuguia.data.model.OpcionesPerfil
import ar.com.estuguia.data.model.Paginado
import ar.com.estuguia.data.model.PerfilResumen
import ar.com.estuguia.data.model.Publicacion
import ar.com.estuguia.data.model.PublicacionCarreras
import ar.com.estuguia.data.model.PublicarCarrerasRequest
import ar.com.estuguia.data.model.ReenviarLeadsRequest
import ar.com.estuguia.data.model.Reenvio
import ar.com.estuguia.data.model.Regeneracion
import ar.com.estuguia.data.model.RegistroPendiente
import ar.com.estuguia.data.model.RegistroRequest
import ar.com.estuguia.data.model.RespuestasTest
import ar.com.estuguia.data.model.ResultadoHistorial
import ar.com.estuguia.data.model.ResultadoTest
import ar.com.estuguia.data.model.ResumenPanel
import ar.com.estuguia.data.model.RevisionCatalogo
import ar.com.estuguia.data.model.SinLeerComunidad
import ar.com.estuguia.data.model.Solicitud
import ar.com.estuguia.data.model.SolicitudCreada
import ar.com.estuguia.data.model.SolicitudInformacionRequest
import ar.com.estuguia.data.model.SolicitudRevocada
import ar.com.estuguia.data.model.Tendencias
import ar.com.estuguia.data.model.TokenRefreshRequest
import ar.com.estuguia.data.model.TokenRefreshResponse
import ar.com.estuguia.data.model.Tokens
import ar.com.estuguia.data.model.VotoComunidad
import kotlinx.serialization.json.JsonObject
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.ResponseBody
import retrofit2.Call
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Part
import retrofit2.http.PartMap
import retrofit2.http.Path
import retrofit2.http.Query
import retrofit2.http.QueryMap
import retrofit2.http.Url

/**
 * Endpoints de `/api/v1/` que usa la app. Contrato: `docs/api/openapi.yaml`.
 * Las rutas son relativas a `BuildConfig.API_BASE_URL`.
 */
interface EstuGuiaApi {

    // --- Panel del equipo (solo `es_equipo`; si no, 403) ----------------

    @GET("admin/resumen/")
    suspend fun resumenAdmin(): ResumenPanel

    /** 25 por página. Los filtros vacíos no se mandan. */
    @GET("admin/catalogo/")
    suspend fun revisionCatalogo(
        @Query("estado") estado: String?,
        @Query("q") texto: String?,
        @Query("incompletas") incompletas: String?,
        @Query("orden") orden: String,
        @Query("page") pagina: Int,
    ): RevisionCatalogo

    @POST("admin/catalogo/publicar/")
    suspend fun publicarCarreras(@Body cuerpo: PublicarCarrerasRequest): PublicacionCarreras

    @GET("admin/carreras/opciones/")
    suspend fun opcionesEditor(): OpcionesEditor

    /** 404 si ya no existe. */
    @GET("admin/carreras/{id}/")
    suspend fun carreraParaEditar(@Path("id") id: Int): CarreraEditor

    /** 400 con los mensajes por campo. */
    @PATCH("admin/carreras/{id}/")
    suspend fun guardarCarrera(@Path("id") id: Int, @Body cambios: JsonObject): CarreraGuardada

    /** Queda en borrador. 400 con los mensajes por campo. */
    @POST("admin/carreras/")
    suspend fun agregarCarrera(@Body datos: JsonObject): CarreraGuardada

    @POST("admin/carreras/{id}/baja/")
    suspend fun darDeBajaCarrera(@Path("id") id: Int): CarreraGuardada

    /** 15 publicaciones por página y las respuestas denunciadas. */
    @GET("admin/moderacion/")
    suspend fun moderacion(@Query("filtro") filtro: String, @Query("page") pagina: Int): Moderacion

    /** 404 si ya no existe; 400 si la acción no es válida. */
    @POST("admin/moderacion/publicaciones/{id}/")
    suspend fun moderarPublicacion(@Path("id") id: Int, @Body cuerpo: AccionModeracionRequest): ModeracionHecha

    @POST("admin/moderacion/respuestas/{id}/")
    suspend fun moderarRespuesta(@Path("id") id: Int, @Body cuerpo: AccionModeracionRequest): ModeracionHecha

    /** Las tarjetas y 15 alertas por página. */
    @GET("admin/monitoreo/")
    suspend fun monitoreo(@Query("filtro") filtro: String, @Query("page") pagina: Int): Monitoreo

    /** 404 si ya no existe; 400 si falta el motivo. Si ya estaba cerrada, 200 con nivel `aviso`. */
    @POST("admin/monitoreo/alertas/{id}/")
    suspend fun cerrarAlerta(@Path("id") id: Int, @Body cuerpo: CerrarAlertaRequest): MensajePanel

    /** 25 por página. */
    @GET("admin/monitoreo/fuentes/")
    suspend fun fuentesMonitoreo(@Query("estado") estado: String?, @Query("page") pagina: Int): FuentesMonitoreo

    /** Agrega los sitios de institutos que falten; no los consulta. */
    @POST("admin/monitoreo/fuentes/importar/")
    suspend fun importarSitios(): MensajePanel

    /** Consulta el sitio en el momento: puede tardar. 404 si ya no existe o está excluida. */
    @POST("admin/monitoreo/fuentes/{id}/chequear/")
    suspend fun chequearFuente(@Path("id") id: Int): MensajePanel

    /** 25 por página. 403 si la cuenta no tiene permiso para ver solicitudes. */
    @GET("admin/leads/")
    suspend fun leads(
        @Query("estado") estado: String?,
        @Query("q") texto: String?,
        @Query("orden") orden: String,
        @Query("page") pagina: Int,
    ): LeadsPanel

    /** 404 si ya no existe. */
    @GET("admin/leads/{id}/")
    suspend fun lead(@Path("id") id: Int): LeadDetalle

    /** Manda los correos en el momento: puede tardar. */
    @POST("admin/leads/reenviar/")
    suspend fun reenviarLeads(@Body cuerpo: ReenviarLeadsRequest): MensajePanel

    /** 25 por página. 403 sin el permiso del Django Admin. */
    @GET("admin/institutos/")
    suspend fun institutosEquipo(@QueryMap filtros: Map<String, String>): InstitutosPanel

    @GET("admin/institutos/opciones/")
    suspend fun opcionesInstituto(): OpcionesInstituto

    /** 400 con los mensajes por campo. */
    @POST("admin/institutos/")
    suspend fun agregarInstituto(@Body datos: JsonObject): InstitutoGuardado

    /** 404 si ya no existe. */
    @GET("admin/institutos/{id}/")
    suspend fun institutoParaEditar(@Path("id") id: Int): InstitutoEditor

    /** 400 con los mensajes por campo. */
    @PATCH("admin/institutos/{id}/")
    suspend fun guardarInstituto(@Path("id") id: Int, @Body cambios: JsonObject): InstitutoGuardado

    /** 25 por página. 403 sin el permiso del Django Admin. */
    @GET("admin/convenios/")
    suspend fun conveniosEquipo(@QueryMap filtros: Map<String, String>): ConveniosPanel

    @GET("admin/convenios/opciones/")
    suspend fun opcionesConvenio(): OpcionesConvenio

    /** 400 con los mensajes por campo. */
    @POST("admin/convenios/")
    suspend fun agregarConvenio(@Body datos: JsonObject): ConvenioGuardado

    /** 404 si ya no existe. */
    @GET("admin/convenios/{id}/")
    suspend fun convenioParaEditar(@Path("id") id: Int): ConvenioEditor

    /** 400 con los mensajes por campo. */
    @PATCH("admin/convenios/{id}/")
    suspend fun guardarConvenio(@Path("id") id: Int, @Body cambios: JsonObject): ConvenioGuardado

    // --- Autenticación ------------------------------------------------

    @POST("auth/login/")
    suspend fun login(@Body cuerpo: LoginRequest): Tokens

    /**
     * Crea la cuenta (RF01). Como la web, queda pendiente hasta abrir el
     * enlace del correo: 201 sin tokens. 400 con un mensaje por campo (ver
     * [parsearErroresDeCampo]); `code: cuenta_pendiente` si ya empezó.
     */
    @POST("auth/registro/")
    suspend fun registro(@Body cuerpo: RegistroRequest): RegistroPendiente

    /** Mismo mensaje exista o no la cuenta; `limitado` si fue hace muy poco. */
    @POST("auth/activacion/reenviar/")
    suspend fun reenviarActivacion(@Body cuerpo: EmailRequest): Reenvio

    /** Siempre 200 (no revela qué correos están registrados). */
    @POST("auth/contrasena/recuperar/")
    suspend fun recuperarContrasena(@Body cuerpo: EmailRequest): Detalle

    /**
     * 200 (ya tenía cuenta) o 201 (cuenta nueva) con los tokens. 400 `faltan_declaraciones` si la cuenta es
     * nueva y faltan las declaraciones; 403 cuenta inactiva; 409 correo
     * vinculado a otra cuenta de Google.
     */
    @POST("auth/google/")
    suspend fun google(@Body cuerpo: GoogleRequest): Response<Tokens>

    /** Responde 205 sin cuerpo; invalida el refresh token. */
    @POST("auth/logout/")
    suspend fun logout(@Body cuerpo: LogoutRequest): Response<Unit>

    // --- Comunidad ----------------------------------------------------

    /** 10 por página; para quien tiene sesión, también lo suyo en moderación. */
    @GET("comunidad/publicaciones/")
    suspend fun publicaciones(
        @Query("q") texto: String?,
        @Query("categoria") categoria: String?,
        @Query("orden") orden: String?,
        @Query("page") pagina: Int,
        /** Solo esa publicación (al abrir una notificación). */
        @Query("publicacion") publicacion: Int? = null,
    ): Paginado<Publicacion>

    @GET("comunidad/notificaciones/")
    suspend fun notificacionesComunidad(@Query("page") pagina: Int = 1): Paginado<NotificacionComunidad>

    @GET("comunidad/notificaciones/sin-leer/")
    suspend fun notificacionesSinLeer(): SinLeerComunidad

    @POST("comunidad/notificaciones/{id}/leida/")
    suspend fun marcarNotificacionLeida(@Path("id") id: Int): NotificacionLeida

    @POST("comunidad/notificaciones/leidas/")
    suspend fun marcarNotificacionesLeidas(): SinLeerComunidad

    @GET("comunidad/opciones/")
    suspend fun opcionesComunidad(): OpcionesComunidad

    /** 201; 400 con un mensaje por campo. */
    @POST("comunidad/publicaciones/")
    suspend fun publicar(@Body publicacion: NuevaPublicacion): AporteEnviado

    /** Igual que [publicar], en multipart porque lleva `adjunto`. */
    @Multipart
    @POST("comunidad/publicaciones/")
    suspend fun publicarConAdjunto(
        @PartMap campos: Map<String, @JvmSuppressWildcards RequestBody>,
        @Part adjunto: MultipartBody.Part,
    ): AporteEnviado

    /** Solo su autor (404 si no). Lo que no se manda queda igual. */
    @PATCH("comunidad/publicaciones/{id}/")
    suspend fun editarPublicacion(@Path("id") id: Int, @Body cambios: EdicionPublicacion): AporteEnviado

    /** Igual que [editarPublicacion], en multipart para reemplazar el `adjunto`. */
    @Multipart
    @PATCH("comunidad/publicaciones/{id}/")
    suspend fun editarPublicacionConAdjunto(
        @Path("id") id: Int,
        @PartMap campos: Map<String, @JvmSuppressWildcards RequestBody>,
        @Part adjunto: MultipartBody.Part,
    ): AporteEnviado

    /** 204; se borra con sus respuestas, votos y adjunto. */
    @DELETE("comunidad/publicaciones/{id}/")
    suspend fun eliminarPublicacion(@Path("id") id: Int): Response<Unit>

    /** Alterna «Guardar» / «Quitar de guardadas». */
    @POST("comunidad/publicaciones/{id}/guardada/")
    suspend fun alternarGuardada(@Path("id") id: Int): GuardadaComunidad

    /** Alterna el voto. 404 si no está publicada. */
    @POST("comunidad/publicaciones/{id}/voto/")
    suspend fun votar(@Path("id") id: Int): VotoComunidad

    /** 201; 400 `{texto}` o `{relacion}`; 404 si no está publicada. */
    @POST("comunidad/publicaciones/{id}/respuestas/")
    suspend fun responder(@Path("id") id: Int, @Body respuesta: NuevaRespuesta): AporteEnviado

    @POST("comunidad/publicaciones/{id}/denuncia/")
    suspend fun denunciar(@Path("id") id: Int, @Body denuncia: NuevaDenuncia): DenunciaComunidad

    /** Solo su autor. 400 `{texto}`; 404 si no es propia. */
    @PATCH("comunidad/respuestas/{id}/")
    suspend fun editarRespuesta(@Path("id") id: Int, @Body cambios: EdicionRespuesta): AporteEnviado

    /** 204; solo su autor. */
    @DELETE("comunidad/respuestas/{id}/")
    suspend fun eliminarRespuesta(@Path("id") id: Int): Response<Unit>

    /** `motivo` obligatorio (400 `{motivo}`); 404 si no está publicada o es propia. */
    @POST("comunidad/respuestas/{id}/denuncia/")
    suspend fun denunciarRespuesta(@Path("id") id: Int, @Body denuncia: NuevaDenuncia): DenunciaComunidad

    /** El adjunto de una publicación (`adjunto.url`): WebP o PDF. */
    @GET
    suspend fun adjuntoComunidad(@Url ruta: String): ResponseBody

    /**
     * Foto de un autor (`autor_foto`): WebP de 256 × 256; 404 sin foto.
     * Recibe la ruta con la versión (`/api/v1/comunidad/autores/7/foto/?v=2`).
     */
    @GET
    suspend fun fotoAutor(@Url ruta: String): ResponseBody

    // --- Perfil -------------------------------------------------------

    /** Datos de la barra superior (nombre, iniciales, consultas sin leer). */
    @GET("perfil/")
    suspend fun perfil(): PerfilResumen

    /**
     * Edita el perfil. El cuerpo se arma a mano ([JsonObject]) para poder
     * mandar `"localidad_id": null` (borrar la zona): el `Json` de la app
     * omite los null. 400 con un mensaje por campo.
     */
    @PATCH("perfil/")
    suspend fun editarPerfil(@Body cambios: JsonObject): PerfilResumen

    @GET("perfil/opciones/")
    suspend fun opcionesPerfil(): OpcionesPerfil

    /** WebP de 256 × 256; 404 sin foto. */
    @GET("perfil/foto/")
    suspend fun fotoPerfil(): ResponseBody

    /** 400 `{detail, code: "foto_invalida"}` con el mensaje de la web. */
    @Multipart
    @PUT("perfil/foto/")
    suspend fun subirFoto(@Part foto: MultipartBody.Part): PerfilResumen

    @DELETE("perfil/foto/")
    suspend fun quitarFoto(): PerfilResumen

    /** `json` o `csv` (ZIP). */
    @GET("perfil/mis-datos/")
    suspend fun misDatos(@Query("formato") formato: String): ResponseBody

    /**
     * Cambiar la contraseña o crear la primera. 400 `{actual|nueva|repetida:
     * [mensajes]}`; 429 pasados los 10 intentos por minuto.
     */
    @POST("perfil/contrasena/")
    suspend fun cambiarContrasena(@Body cuerpo: ContrasenaRequest): CambioContrasena

    /** 204; 400 `{detail, code: "cuenta_no_eliminable"}`. */
    @POST("perfil/eliminar-cuenta/")
    suspend fun eliminarCuenta(@Body cuerpo: EliminarCuentaRequest): Response<Unit>

    // --- Catálogo -----------------------------------------------------

    /** Portada: total, burbujas, áreas, destacadas y popularidad. */
    @GET("catalogo/inicio/")
    suspend fun inicio(): Inicio

    /** Grupos de casillas, áreas con cantidad y órdenes del buscador. */
    @GET("catalogo/filtros/")
    suspend fun filtros(): OpcionesBuscador

    /** Carreras en tendencia en la zona (RF13). */
    @GET("catalogo/tendencias/")
    suspend fun tendencias(@Query("provincia") provincias: List<String> = emptyList()): Tendencias

    /**
     * Búsqueda y filtros de carreras (RF04), 12 por página como la web.
     * Las listas vacías y los null se omiten. Mandar `page_size` (las
     * sugerencias del inicio) hace que no cuente como búsqueda.
     */
    @GET("catalogo/carreras/")
    suspend fun carreras(
        @Query("q") q: String? = null,
        @Query("provincia") provincias: List<String> = emptyList(),
        @Query("modalidad") modalidades: List<String> = emptyList(),
        @Query("duracion") duraciones: List<String> = emptyList(),
        @Query("turno") turnos: List<String> = emptyList(),
        @Query("gestion") gestiones: List<String> = emptyList(),
        @Query("area") area: Int? = null,
        @Query("orden") orden: String? = null,
        @Query("page") pagina: Int = 1,
        @Query("page_size") tamanioPagina: Int? = null,
    ): Paginado<CarreraLista>

    /** Ficha de carrera (RF05) con favorito, solicitud e interés. */
    @GET("catalogo/carreras/{id}/")
    suspend fun carrera(@Path("id") id: Int): CarreraFicha

    @GET("catalogo/institutos/{id}/")
    suspend fun instituto(@Path("id") id: Int): InstitutoFicha

    /** Guarda la carrera en favoritos (RF09). Requiere sesión. */
    @POST("catalogo/carreras/{id}/favorito/")
    suspend fun guardarFavorito(@Path("id") id: Int): FavoritoEstado

    /** Quita la carrera de favoritos. Requiere sesión. */
    @DELETE("catalogo/carreras/{id}/favorito/")
    suspend fun quitarFavorito(@Path("id") id: Int): FavoritoEstado

    /**
     * Pide información al instituto (RF10). 201 si la creó, 200 si ya había
     * una vigente; 400 `solicitud_no_permitida` con el motivo en `detail`.
     */
    @POST("catalogo/carreras/{id}/solicitar-informacion/")
    suspend fun solicitarInformacion(
        @Path("id") id: Int,
        @Body cuerpo: SolicitudInformacionRequest,
    ): SolicitudCreada

    // -----------------------------------------------------------------
    // Mis favoritos y Mis consultas (requieren sesión)
    // -----------------------------------------------------------------

    /** Carreras guardadas, la más reciente primero. */
    @GET("cuenta/favoritos/")
    suspend fun misFavoritos(): List<Favorito>

    /** Quita una carrera desde «Mis favoritos» (204; 404 si no estaba). */
    @DELETE("cuenta/favoritos/{carreraId}/")
    suspend fun quitarDeMisFavoritos(@Path("carreraId") carreraId: Int): Response<Unit>

    /** Solicitudes de información, la más reciente primero. */
    @GET("cuenta/solicitudes/")
    suspend fun misSolicitudes(): List<Solicitud>

    @POST("cuenta/solicitudes/{id}/revocar/")
    suspend fun revocarSolicitud(@Path("id") id: Int): SolicitudRevocada

    /** Conversaciones, la de actividad más reciente primero. */
    @GET("cuenta/consultas/")
    suspend fun misConsultas(): List<ConsultaLista>

    /** El hilo; marca como leídas las respuestas del instituto. */
    @GET("cuenta/consultas/{id}/")
    suspend fun consulta(@Path("id") id: Int): ConsultaDetalle

    /** 201 con el hilo actualizado; 400 `mensaje_no_permitido` con `detail`. */
    @POST("cuenta/consultas/{id}/mensajes/")
    suspend fun enviarMensaje(@Path("id") id: Int, @Body cuerpo: MensajeNuevo): ConsultaDetalle

    @POST("cuenta/consultas/{id}/cerrar/")
    suspend fun cerrarConsulta(@Path("id") id: Int): ConsultaCerrada

    // --- Test vocacional ----------------------------------------------
    // Requiere sesión.

    @GET("test/cuestionario/")
    suspend fun cuestionario(): Cuestionario

    /**
     * Calcula el puntaje (reglas fijas) y la devolución. 201; 400
     * `{detail, code}` si cambió la versión o faltan respuestas. Puede
     * tardar mientras responde la IA (ver el tiempo de espera en [ClienteApi]).
     */
    @POST("test/resultado/")
    suspend fun responderTest(@Body cuerpo: RespuestasTest): ResultadoTest

    @GET("test/resultados/")
    suspend fun historialTest(): List<ResultadoHistorial>

    @GET("test/resultados/{id}/")
    suspend fun resultadoTest(@Path("id") id: Int): ResultadoTest

    @POST("test/resultados/{id}/regenerar/")
    suspend fun regenerarResultado(@Path("id") id: Int): Regeneracion

    /** 204; 404 si no es propio. */
    @DELETE("test/resultados/{id}/")
    suspend fun borrarResultado(@Path("id") id: Int): Response<Unit>
}

/**
 * Refresco del token, aparte porque lo usa el [TokenAuthenticator] de forma
 * síncrona y con un cliente sin autenticador (para no entrar en bucle).
 */
interface AuthRefreshApi {

    @POST("auth/token/refrescar/")
    fun refrescar(@Body cuerpo: TokenRefreshRequest): Call<TokenRefreshResponse>
}
