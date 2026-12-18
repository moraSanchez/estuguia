"""Serializers del panel del equipo (app Android)."""
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from django.utils.timesince import timeuntil

from apps.api.catalogo.serializers import OpcionSerializer
from apps.catalogo import selectors as catalogo_selectors
from apps.catalogo.selectors import (
    etiqueta_sede,
    pagos_de_convenio,
    sedes_de_instituto,
)
from apps.comunidad import selectors as comunidad_selectors
from apps.comunidad.models import alias
from apps.interacciones.auditoria import duracion
from apps.interacciones.services import ESTADOS_A_ENVIAR
from apps.monitoreo.models import MonitorFuente
from apps.monitoreo.services import ESTADOS_ABIERTOS


class ResumenCatalogoSerializer(serializers.Serializer):
    borradores = serializers.IntegerField()
    publicadas = serializers.IntegerField()
    incompletas = serializers.IntegerField(
        help_text="Borradores sin área, título o duración."
    )
    listas_para_publicar = serializers.IntegerField(
        help_text="Borradores con los datos completos."
    )


class ResumenAlertasSerializer(serializers.Serializer):
    abiertas = serializers.IntegerField(
        help_text="Pendientes o con error de fuente."
    )
    altas = serializers.IntegerField(
        help_text="De las abiertas, las de prioridad alta."
    )


class ResumenModeracionSerializer(serializers.Serializer):
    pendientes = serializers.IntegerField()
    denunciadas = serializers.IntegerField()
    ocultas = serializers.IntegerField()
    respuestas = serializers.IntegerField()
    por_revisar = serializers.IntegerField(
        help_text="Pendientes + denunciadas + respuestas, como la web."
    )


class ResumenPanelSerializer(serializers.Serializer):
    catalogo = ResumenCatalogoSerializer()
    alertas = ResumenAlertasSerializer()
    moderacion = ResumenModeracionSerializer()


# ---------------------------------------------------------------------
# Moderación de la comunidad
# ---------------------------------------------------------------------
class _AporteModeracionSerializer(serializers.Serializer):
    """Lo común a publicaciones y respuestas en el panel."""

    id = serializers.IntegerField()
    texto = serializers.CharField()
    autor = serializers.SerializerMethodField(
        help_text="Alias público («Lucía M.»)."
    )
    autor_email = serializers.EmailField(
        source="autor.email", help_text="Solo lo ve el equipo, como en la web."
    )
    relacion_nombre = serializers.CharField(source="get_relacion_display")
    creada_en = serializers.DateTimeField()

    def get_autor(self, objeto) -> str:
        return alias(objeto.autor)


class DenunciaPendienteSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    motivo = serializers.CharField(help_text="Vacío si no se indicó.")
    creada_en = serializers.DateTimeField()


class PublicacionModeracionSerializer(_AporteModeracionSerializer):
    titulo = serializers.CharField()
    tipo = serializers.CharField(help_text="`consulta` o `resena`.")
    tipo_nombre = serializers.CharField(source="get_tipo_display")
    categoria_nombre = serializers.CharField(
        source="get_categoria_display", help_text="Vacía en las reseñas."
    )
    estado = serializers.CharField(
        help_text="`pendiente`, `publicada`, `rechazada` u `oculta`."
    )
    estado_nombre = serializers.CharField(source="get_estado_display")
    instituto = serializers.CharField(
        source="instituto.nombre", allow_null=True, default=None
    )
    puntaje = serializers.IntegerField(allow_null=True)
    moderada_por = serializers.SerializerMethodField()
    denuncias = DenunciaPendienteSerializer(
        source="denuncias_pendientes", many=True,
        help_text="Solo las que falta revisar.",
    )
    acciones = serializers.SerializerMethodField(
        help_text="Botones para mostrar, en orden: `publicar`, `rechazar`, "
                  "`ocultar`, `desestimar`, `eliminar`."
    )

    def get_moderada_por(self, publicacion) -> str | None:
        admin = publicacion.moderada_por
        return (admin.nombre or admin.email) if admin else None

    def get_acciones(self, publicacion) -> list[str]:
        return comunidad_selectors.acciones_publicacion(publicacion)


class RespuestaModeracionSerializer(_AporteModeracionSerializer):
    """Solo llegan respuestas con denuncias sin revisar."""

    publicacion_titulo = serializers.CharField(source="publicacion.titulo")
    estado = serializers.CharField(
        help_text="`publicada` (botón «Desestimar denuncias») o `pendiente` "
                  "(oculta por el umbral; botón «Publicar»). Las dos usan "
                  "la acción `publicar`."
    )
    estado_nombre = serializers.CharField(source="get_estado_display")
    denuncias = DenunciaPendienteSerializer(
        source="denuncias_pendientes", many=True,
        help_text="Solo las que falta revisar.",
    )


class FiltroPanelSerializer(serializers.Serializer):
    valor = serializers.CharField()
    etiqueta = serializers.CharField()
    cantidad = serializers.IntegerField(
        allow_null=True,
        help_text="`null` en «Publicadas» y «Rechazadas», como la web.",
    )


class ModeracionSerializer(serializers.Serializer):
    """La pestaña Moderación completa, como `/panel/moderacion/`."""

    resumen = ResumenModeracionSerializer()
    alertas = ResumenAlertasSerializer()
    filtro = serializers.CharField(help_text="El que se aplicó.")
    filtros = FiltroPanelSerializer(many=True)
    pagina = serializers.IntegerField()
    paginas = serializers.IntegerField()
    publicaciones = PublicacionModeracionSerializer(many=True)
    respuestas = RespuestaModeracionSerializer(
        many=True, help_text="Hasta 30 en moderación, la más antigua primero."
    )


class AccionPublicacionSerializer(serializers.Serializer):
    accion = serializers.CharField(
        help_text="`publicar`, `rechazar`, `ocultar`, `desestimar` (las "
                  "denuncias) o `eliminar`."
    )


class AccionRespuestaSerializer(serializers.Serializer):
    accion = serializers.CharField(
        help_text="`publicar`, `rechazar` o `eliminar`."
    )


class ModeracionHechaSerializer(serializers.Serializer):
    mensaje = serializers.CharField(help_text="El mismo texto que la web.")


# ---------------------------------------------------------------------
# Revisión del catálogo
# ---------------------------------------------------------------------
class CarreraRevisionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()
    titulo = serializers.CharField(help_text="Vacío si falta.")
    instituto = serializers.CharField(source="instituto.nombre")
    fuente = serializers.CharField(
        source="fuente.url_o_documento",
        help_text="URL o nombre del documento.",
    )
    estado = serializers.CharField(help_text="`borrador` o `publicada`.")
    faltan = serializers.ListField(
        child=serializers.CharField(),
        source="campos_faltantes_para_publicar",
        help_text="Datos que faltan para publicarla; vacía si está completa.",
    )
    accion = serializers.SerializerMethodField(
        help_text="Botón de la fila: `publicar`, `completar` o `revisar`. "
                  "Solo se seleccionan las de `publicar`."
    )

    def get_accion(self, carrera) -> str:
        return catalogo_selectors.accion_de_revision(carrera)


class RevisionCatalogoSerializer(serializers.Serializer):
    """La revisión del catálogo completa, como `/panel/`."""

    resumen = ResumenCatalogoSerializer()
    alertas = ResumenAlertasSerializer()
    moderacion_por_revisar = serializers.IntegerField(
        help_text="Contador de la pestaña Moderación."
    )
    estados = FiltroPanelSerializer(many=True)
    ordenes = OpcionSerializer(many=True)
    orden = serializers.CharField(help_text="El que se aplicó.")
    pagina = serializers.IntegerField()
    paginas = serializers.IntegerField()
    puede_crear = serializers.BooleanField(
        help_text="La cuenta puede agregar carreras."
    )
    carreras = CarreraRevisionSerializer(many=True)


class PublicarCarrerasSerializer(serializers.Serializer):
    carreras = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2147483647),
        help_text="Ids de las carreras elegidas.",
    )


class MensajePanelSerializer(serializers.Serializer):
    nivel = serializers.CharField(help_text="`exito` o `aviso`.")
    texto = serializers.CharField(help_text="El mismo texto que la web.")


class PublicacionCarrerasSerializer(serializers.Serializer):
    mensajes = MensajePanelSerializer(many=True)


# ---------------------------------------------------------------------
# Editor de carreras
# ---------------------------------------------------------------------
class OpcionIdSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    etiqueta = serializers.CharField(source="__str__")


class FuenteEditorSerializer(OpcionIdSerializer):
    url_o_documento = serializers.CharField()


class OpcionesEditorSerializer(serializers.Serializer):
    """Las listas del editor, con los textos y el orden de la web."""

    areas = OpcionIdSerializer(many=True)
    fuentes = OpcionIdSerializer(many=True)
    tipos_fuente = OpcionSerializer(many=True)
    modalidades = OpcionSerializer(many=True)
    institutos = OpcionIdSerializer(many=True)


class SedeEditorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    etiqueta = serializers.SerializerMethodField()

    def get_etiqueta(self, sede) -> str:
        return etiqueta_sede(sede)


class OfertaEditorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    sede = serializers.IntegerField(source="sede_id")
    modalidad = serializers.CharField()
    turnos = serializers.CharField(help_text="Vacío si falta.")


class PeriodoEditorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    ciclo_lectivo = serializers.IntegerField()
    fecha_inicio = serializers.DateField()
    fecha_fin = serializers.DateField()


class CarreraEditorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    instituto = serializers.CharField(source="instituto.nombre")
    nombre = serializers.CharField()
    titulo = serializers.CharField(help_text="Vacío si falta.")
    area = serializers.IntegerField(source="area_id", allow_null=True)
    duracion_anios = serializers.DecimalField(
        max_digits=3, decimal_places=1, allow_null=True
    )
    requisitos = serializers.CharField()
    fuente = FuenteEditorSerializer()
    estado = serializers.CharField(
        help_text="`borrador`, `publicada` o `dada_de_baja`."
    )
    estado_nombre = serializers.CharField(source="get_estado_display")
    verificado_en = serializers.DateTimeField(allow_null=True)
    faltan = serializers.ListField(
        child=serializers.CharField(),
        source="campos_faltantes_para_publicar",
        help_text="Datos que faltan para publicarla.",
    )
    sedes = serializers.SerializerMethodField(
        help_text="Las del instituto: las únicas que se pueden elegir."
    )
    ofertas = OfertaEditorSerializer(many=True)
    periodos = PeriodoEditorSerializer(
        many=True, source="periodos_inscripcion"
    )

    @extend_schema_field(SedeEditorSerializer(many=True))
    def get_sedes(self, carrera):
        return SedeEditorSerializer(
            sedes_de_instituto(carrera.instituto_id), many=True
        ).data


class _CambiosFilaSerializer(serializers.Serializer):
    id = serializers.IntegerField(
        required=False, allow_null=True, help_text="Sin `id`, es nueva."
    )
    quitar = serializers.BooleanField(required=False)


class CambiosOfertaSerializer(_CambiosFilaSerializer):
    sede = serializers.IntegerField(allow_null=True)
    modalidad = serializers.CharField(allow_blank=True)
    turnos = serializers.CharField(allow_blank=True)


class CambiosPeriodoSerializer(_CambiosFilaSerializer):
    ciclo_lectivo = serializers.CharField(allow_blank=True)
    fecha_inicio = serializers.CharField(
        allow_blank=True, help_text="`AAAA-MM-DD`."
    )
    fecha_fin = serializers.CharField(
        allow_blank=True, help_text="`AAAA-MM-DD`."
    )


class CambiosCarreraSerializer(serializers.Serializer):
    """Entrada del editor. Lo que no se manda no cambia.

    Acá solo se revisan los tipos; las reglas son las de
    ``CarreraEditorForm``, las mismas que las de la web.
    """

    nombre = serializers.CharField(allow_blank=True)
    titulo = serializers.CharField(allow_blank=True)
    area = serializers.IntegerField(allow_null=True)
    duracion_anios = serializers.CharField(
        allow_blank=True, allow_null=True, help_text="Ej.: `3` o `2.5`."
    )
    requisitos = serializers.CharField(allow_blank=True)
    fuente = serializers.IntegerField(allow_null=True)
    nueva_fuente_tipo = serializers.CharField(
        allow_blank=True,
        help_text="Con una fuente nueva, reemplaza a `fuente`.",
    )
    nueva_fuente_url = serializers.CharField(allow_blank=True)
    nueva_fuente_fecha = serializers.CharField(
        allow_blank=True, allow_null=True, help_text="`AAAA-MM-DD`."
    )
    publicar = serializers.BooleanField(
        help_text="Además de guardar, publicarla y verificarla hoy."
    )
    ofertas = CambiosOfertaSerializer(
        many=True,
        help_text="Solo las filas nuevas, cambiadas o a quitar, con todos "
                  "sus datos. Las demás no se tocan.",
    )
    periodos = CambiosPeriodoSerializer(
        many=True, help_text="Igual que `ofertas`."
    )


class NuevaCarreraSerializer(serializers.Serializer):
    """Entrada del alta; las reglas son las de ``CarreraNuevaForm``."""

    instituto = serializers.IntegerField(allow_null=True)
    nombre = serializers.CharField(allow_blank=True)
    fuente = serializers.IntegerField(allow_null=True)
    nueva_fuente_tipo = serializers.CharField(
        allow_blank=True,
        help_text="Con una fuente nueva, reemplaza a `fuente`.",
    )
    nueva_fuente_url = serializers.CharField(allow_blank=True)
    nueva_fuente_fecha = serializers.CharField(
        allow_blank=True, allow_null=True, help_text="`AAAA-MM-DD`."
    )


class CarreraGuardadaSerializer(serializers.Serializer):
    mensaje = serializers.CharField(help_text="El mismo texto que la web.")
    carrera = CarreraEditorSerializer()


# ---------------------------------------------------------------------
# Monitoreo de fuentes
# ---------------------------------------------------------------------
class ResumenFuentesSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    activas = serializers.IntegerField()
    con_error = serializers.IntegerField()
    pausadas = serializers.IntegerField(help_text="Pausadas o excluidas.")


class CorridaMonitoreoSerializer(serializers.Serializer):
    iniciada_en = serializers.DateTimeField()
    origen = serializers.CharField(
        help_text="`comando` (revisión automática) o `panel`."
    )
    lanzada_por = serializers.SerializerMethodField()
    fuentes_revisadas = serializers.IntegerField()
    cambios = serializers.IntegerField()
    errores = serializers.IntegerField()

    def get_lanzada_por(self, corrida) -> str | None:
        usuario = corrida.lanzada_por
        return (usuario.nombre or usuario.email) if usuario else None


class LineaCambioSerializer(serializers.Serializer):
    tipo = serializers.CharField(help_text="`agregada`, `quitada` o `nota`.")
    texto = serializers.CharField()


class AlertaCambioSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    instituto_id = serializers.IntegerField(source="monitor.instituto_id")
    instituto = serializers.CharField(source="monitor.instituto.nombre")
    url = serializers.CharField(source="monitor.url")
    detectada_en = serializers.DateTimeField()
    prioridad = serializers.CharField(help_text="`alta`, `media` o `baja`.")
    prioridad_nombre = serializers.CharField(source="get_prioridad_display")
    estado = serializers.CharField(
        help_text="`pendiente`, `error_fuente`, `revisada` o `descartada`."
    )
    estado_nombre = serializers.CharField(source="get_estado_display")
    abierta = serializers.SerializerMethodField(
        help_text="Si todavía se puede revisar o descartar."
    )
    lineas = serializers.SerializerMethodField(
        help_text="El extracto del cambio, línea por línea."
    )
    motivo_descarte = serializers.SerializerMethodField(
        help_text="Solo en las descartadas; si no, vacío."
    )
    cerrada_por = serializers.SerializerMethodField()

    def get_abierta(self, alerta) -> bool:
        return alerta.estado in ESTADOS_ABIERTOS

    @extend_schema_field(LineaCambioSerializer(many=True))
    def get_lineas(self, alerta):
        return [
            {"tipo": tipo, "texto": texto} for tipo, texto in alerta.lineas
        ]

    def get_motivo_descarte(self, alerta) -> str:
        if alerta.estado != alerta.Estado.DESCARTADA:
            return ""
        return alerta.motivo_descarte

    def get_cerrada_por(self, alerta) -> str | None:
        admin = alerta.revisada_por
        return (admin.nombre or admin.email) if admin else None


class MonitoreoSerializer(serializers.Serializer):
    """Tarjetas y bandeja de alertas de `/panel/monitoreo/`."""

    resumen = ResumenAlertasSerializer()
    fuentes = ResumenFuentesSerializer()
    corrida = CorridaMonitoreoSerializer(
        allow_null=True, help_text="La última; `null` si nunca hubo."
    )
    moderacion_por_revisar = serializers.IntegerField(
        help_text="Para el contador de la pestaña Moderación."
    )
    filtro = serializers.CharField(help_text="El que se aplicó.")
    filtros = OpcionSerializer(many=True)
    pagina = serializers.IntegerField()
    paginas = serializers.IntegerField()
    alertas = AlertaCambioSerializer(many=True)


class CerrarAlertaSerializer(serializers.Serializer):
    accion = serializers.CharField(help_text="`revisar` o `descartar`.")
    motivo = serializers.CharField(
        required=False, allow_blank=True,
        help_text="Obligatorio para descartar.",
    )


class FuenteMonitoreoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    instituto = serializers.CharField(source="instituto.nombre")
    url = serializers.CharField()
    estado = serializers.CharField(
        help_text="`activo`, `pausado`, `con_error` o `excluido`."
    )
    estado_nombre = serializers.CharField(source="get_estado_display")
    alertas_abiertas = serializers.IntegerField()
    ultimo_chequeo = serializers.DateTimeField(allow_null=True)
    ultimo_cambio = serializers.DateTimeField(allow_null=True)
    fallos_consecutivos = serializers.IntegerField()
    ultimo_error = serializers.CharField(help_text="Vacío si no falló.")
    se_puede_chequear = serializers.SerializerMethodField(
        help_text="`false` en las excluidas: no llevan «Chequear ahora»."
    )

    def get_se_puede_chequear(self, fuente) -> bool:
        return fuente.estado != MonitorFuente.Estado.EXCLUIDO


class FuentesMonitoreoSerializer(serializers.Serializer):
    """La lista de fuentes de `/panel/monitoreo/`."""

    estado = serializers.CharField(
        help_text="El que se aplicó; vacío si son todas."
    )
    estados = OpcionSerializer(many=True)
    pagina = serializers.IntegerField()
    paginas = serializers.IntegerField()
    fuentes = FuenteMonitoreoSerializer(many=True)


# ---------------------------------------------------------------------
# Solicitudes de información (leads)
# ---------------------------------------------------------------------
class _LeadSerializer(serializers.Serializer):
    """Lo común a la lista y al detalle. Nunca el texto de los mensajes."""

    id = serializers.IntegerField()
    estudiante = serializers.SerializerMethodField(
        help_text="`null` si revocó su consentimiento."
    )
    email = serializers.SerializerMethodField(
        help_text="`null` si revocó su consentimiento."
    )
    carrera = serializers.CharField(source="carrera.nombre")
    instituto = serializers.CharField(source="carrera.instituto.nombre")
    estado = serializers.CharField()
    estado_nombre = serializers.CharField(source="get_estado_display")
    consentimiento_en = serializers.DateTimeField()

    def get_estudiante(self, lead) -> str | None:
        return None if lead.revocado_en else lead.usuario.nombre

    def get_email(self, lead) -> str | None:
        return None if lead.revocado_en else lead.usuario.email


class LeadPanelSerializer(_LeadSerializer):
    cantidad_mensajes = serializers.IntegerField()
    ultima_actividad = serializers.DateTimeField()
    primera_respuesta = serializers.SerializerMethodField(
        help_text="Cuánto tardó el instituto («3 h 20 min»); `null` si no "
                  "respondió."
    )
    se_puede_reenviar = serializers.SerializerMethodField(
        help_text="Solo las pendientes o con error de envío."
    )

    def get_primera_respuesta(self, lead) -> str | None:
        if lead.primera_respuesta_en is None:
            return None
        return duracion(lead.primera_respuesta_en - lead.consentimiento_en)

    def get_se_puede_reenviar(self, lead) -> bool:
        return lead.estado in ESTADOS_A_ENVIAR and not lead.revocado_en


class LeadsPanelSerializer(serializers.Serializer):
    """Las solicitudes de información, como la lista del Django Admin."""

    total = serializers.IntegerField(help_text="Con los filtros aplicados.")
    estado = serializers.CharField(
        help_text="El que se aplicó; vacío si son todas."
    )
    estados = OpcionSerializer(many=True)
    orden = serializers.CharField(help_text="El que se aplicó.")
    ordenes = OpcionSerializer(many=True)
    pagina = serializers.IntegerField()
    paginas = serializers.IntegerField()
    leads = LeadPanelSerializer(many=True)


class EventoLeadSerializer(serializers.Serializer):
    fecha = serializers.DateTimeField()
    actor = serializers.CharField(
        help_text="`estudiante`, `instituto` o `sistema`."
    )
    accion = serializers.CharField()
    detalles = serializers.ListField(child=serializers.CharField())
    tipo = serializers.CharField(
        help_text="`ok`, `mensaje`, `neutro` o `alerta`."
    )


class LeadDetalleSerializer(_LeadSerializer):
    """La auditoría de un lead: solo metadatos (Ley 25.326).

    Recibe el lead y, en el contexto, ``auditoria``
    (``resumen_auditoria``).
    """

    carrera_id = serializers.IntegerField()
    instituto_id = serializers.IntegerField(source="carrera.instituto_id")
    cantidad_mensajes = serializers.SerializerMethodField()
    cantidad_estudiante = serializers.SerializerMethodField()
    cantidad_instituto = serializers.SerializerMethodField()
    primera_respuesta = serializers.SerializerMethodField(
        help_text="`null` si el instituto no respondió."
    )
    visto_en = serializers.DateTimeField(allow_null=True)
    cerrado_en = serializers.DateTimeField(allow_null=True)
    revocado_en = serializers.DateTimeField(allow_null=True)
    enlace_vence_en = serializers.DateTimeField(
        source="token_vence_en", allow_null=True
    )
    enlace_vencido = serializers.SerializerMethodField()
    enlace_vence_en_texto = serializers.SerializerMethodField(
        help_text="«2 semanas, 3 días»; vacío si venció o no vence."
    )
    eventos = serializers.SerializerMethodField(
        help_text="Del más viejo al más nuevo."
    )

    @property
    def _auditoria(self):
        return self.context["auditoria"]

    def get_cantidad_mensajes(self, lead) -> int:
        return self._auditoria["cantidad_mensajes"]

    def get_cantidad_estudiante(self, lead) -> int:
        return self._auditoria["cantidad_estudiante"]

    def get_cantidad_instituto(self, lead) -> int:
        return self._auditoria["cantidad_instituto"]

    def get_primera_respuesta(self, lead) -> str | None:
        return self._auditoria["primera_respuesta"]

    def get_enlace_vencido(self, lead) -> bool:
        return self._auditoria["token_vencido"]

    def get_enlace_vence_en_texto(self, lead) -> str:
        if lead.token_vence_en is None or self._auditoria["token_vencido"]:
            return ""
        return timeuntil(lead.token_vence_en)

    @extend_schema_field(EventoLeadSerializer(many=True))
    def get_eventos(self, lead):
        return EventoLeadSerializer(
            self._auditoria["eventos"], many=True
        ).data


class ReenviarLeadsSerializer(serializers.Serializer):
    leads = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2147483647),
        allow_empty=False,
        help_text="Ids de las solicitudes elegidas.",
    )


# ---------------------------------------------------------------------
# Institutos y convenios
# ---------------------------------------------------------------------
class _PaginaSerializer(serializers.Serializer):
    total = serializers.IntegerField(help_text="Con los filtros aplicados.")
    orden = serializers.CharField(help_text="El que se aplicó.")
    ordenes = OpcionSerializer(many=True)
    pagina = serializers.IntegerField()
    paginas = serializers.IntegerField()
    puede_crear = serializers.BooleanField()


class _PermisosRegistroSerializer(serializers.Serializer):
    """Los permisos de la cuenta sobre el registro, en el contexto."""

    puede_editar = serializers.SerializerMethodField()

    def get_puede_editar(self, registro) -> bool:
        return self.context["puede_editar"]


class InstitutoPanelSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()
    cue = serializers.CharField(help_text="Vacío si falta.")
    gestion = serializers.CharField(help_text="`privada` o `estatal`.")
    gestion_nombre = serializers.CharField(source="get_gestion_display")
    convenio_activo = serializers.BooleanField()
    verificado_en = serializers.DateTimeField(allow_null=True)
    cantidad_sedes = serializers.IntegerField()


class InstitutosPanelSerializer(_PaginaSerializer):
    gestiones = OpcionSerializer(many=True)
    institutos = InstitutoPanelSerializer(many=True)


class SedeInstitutoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    direccion = serializers.CharField()
    localidad = serializers.IntegerField(source="localidad_id")
    lat = serializers.DecimalField(
        max_digits=9, decimal_places=6, allow_null=True
    )
    lng = serializers.DecimalField(
        max_digits=9, decimal_places=6, allow_null=True
    )
    cueanexo = serializers.CharField(allow_null=True)
    cantidad_carreras = serializers.IntegerField(
        help_text="Carreras que se dictan ahí: si se quita la sede, pierden "
                  "esa oferta."
    )


class InstitutoEditorSerializer(_PermisosRegistroSerializer):
    id = serializers.IntegerField()
    nombre = serializers.CharField()
    cue = serializers.CharField()
    gestion = serializers.CharField()
    sitio_web = serializers.CharField()
    email_contacto = serializers.CharField()
    telefono = serializers.CharField()
    redes_sociales = serializers.DictField(
        help_text="`{red: url}`, como `{\"instagram\": \"https://…\"}`."
    )
    convenio_activo = serializers.BooleanField()
    verificado_en = serializers.DateTimeField(allow_null=True)
    sedes = SedeInstitutoSerializer(many=True)


class OpcionesInstitutoSerializer(serializers.Serializer):
    gestiones = OpcionSerializer(many=True)
    localidades = OpcionIdSerializer(many=True)
    fuentes = OpcionIdSerializer(many=True)
    tipos_fuente = OpcionSerializer(many=True)


class CambiosSedeSerializer(_CambiosFilaSerializer):
    direccion = serializers.CharField(allow_blank=True)
    localidad = serializers.IntegerField(allow_null=True)
    lat = serializers.CharField(allow_blank=True)
    lng = serializers.CharField(allow_blank=True)
    cueanexo = serializers.CharField(allow_blank=True)


class CambiosInstitutoSerializer(serializers.Serializer):
    """Entrada del editor. Lo que no se manda no cambia.

    Acá solo se revisan los tipos; las reglas son las de
    ``InstitutoEditorForm``. Hay que mandar ``fuente`` o una nueva.
    """

    nombre = serializers.CharField(allow_blank=True)
    cue = serializers.CharField(allow_blank=True)
    gestion = serializers.CharField(allow_blank=True)
    sitio_web = serializers.CharField(allow_blank=True)
    email_contacto = serializers.CharField(allow_blank=True)
    telefono = serializers.CharField(allow_blank=True)
    redes_sociales = serializers.DictField()
    convenio_activo = serializers.BooleanField()
    verificado_en = serializers.CharField(
        allow_blank=True, help_text="`AAAA-MM-DD`; vacío para borrarla."
    )
    fuente = serializers.IntegerField(allow_null=True)
    nueva_fuente_tipo = serializers.CharField(allow_blank=True)
    nueva_fuente_url = serializers.CharField(allow_blank=True)
    nueva_fuente_fecha = serializers.CharField(allow_blank=True)
    sedes = CambiosSedeSerializer(many=True)


class InstitutoGuardadoSerializer(serializers.Serializer):
    mensaje = serializers.CharField()
    instituto = InstitutoEditorSerializer()


class ConvenioPanelSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    instituto = serializers.IntegerField(source="instituto_id")
    instituto_nombre = serializers.CharField(source="instituto.nombre")
    tipo = serializers.CharField()
    tipo_nombre = serializers.CharField(source="get_tipo_display")
    email_contacto = serializers.CharField()
    fecha_inicio = serializers.DateField()
    estado = serializers.CharField()
    estado_nombre = serializers.CharField(source="get_estado_display")
    plan = serializers.CharField()
    plan_nombre = serializers.CharField(source="get_plan_display")
    estado_suscripcion = serializers.CharField()
    estado_suscripcion_nombre = serializers.CharField(
        source="get_estado_suscripcion_display"
    )
    suscripcion_vence = serializers.DateField(allow_null=True)


class OpcionesConvenioSerializer(serializers.Serializer):
    tipos = OpcionSerializer(many=True)
    estados = OpcionSerializer(many=True)
    planes = OpcionSerializer(many=True)
    estados_suscripcion = OpcionSerializer(many=True)


class ConveniosPanelSerializer(
    _PaginaSerializer, OpcionesConvenioSerializer
):
    convenios = ConvenioPanelSerializer(many=True)


class OpcionesEditorConvenioSerializer(OpcionesConvenioSerializer):
    institutos = OpcionIdSerializer(many=True)


class ConvenioEditorSerializer(
    ConvenioPanelSerializer, _PermisosRegistroSerializer
):
    suscripcion_inicio = serializers.DateField(allow_null=True)
    cancelar_al_vencer = serializers.BooleanField()
    cancelacion_solicitada_en = serializers.DateTimeField(allow_null=True)
    pagos = serializers.SerializerMethodField(
        help_text="Pagos con Mercado Pago registrados."
    )
    pagos_aprobados = serializers.SerializerMethodField()

    def get_pagos(self, convenio) -> int:
        return pagos_de_convenio(convenio)[0]

    def get_pagos_aprobados(self, convenio) -> int:
        return pagos_de_convenio(convenio)[1]


class CambiosConvenioSerializer(serializers.Serializer):
    """Entrada del editor. Lo que no se manda no cambia; las reglas son
    las de ``ConvenioEditorForm``."""

    instituto = serializers.IntegerField(allow_null=True)
    tipo = serializers.CharField(allow_blank=True)
    email_contacto = serializers.CharField(allow_blank=True)
    fecha_inicio = serializers.CharField(
        allow_blank=True, help_text="`AAAA-MM-DD`."
    )
    estado = serializers.CharField(allow_blank=True)
    plan = serializers.CharField(allow_blank=True)
    estado_suscripcion = serializers.CharField(allow_blank=True)
    suscripcion_inicio = serializers.CharField(allow_blank=True)
    suscripcion_vence = serializers.CharField(allow_blank=True)
    cancelar_al_vencer = serializers.BooleanField()


class ConvenioGuardadoSerializer(serializers.Serializer):
    mensaje = serializers.CharField()
    convenio = ConvenioEditorSerializer()
