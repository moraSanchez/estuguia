"""Panel del equipo en la app: mismas reglas y datos que ``/panel/``.

Los contadores salen de los ``selectors`` de cada app, los mismos que
usan las tarjetas del panel de la web.
"""
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from django.core.exceptions import ValidationError
from django.forms.models import model_to_dict

from apps.api.permisos import (
    EsEquipo,
    PermisoDeModelo,
    PuedeVerLeads,
    tiene_permiso,
)
from apps.catalogo import selectors as catalogo_selectors
from apps.catalogo import services as catalogo_services
from apps.catalogo.forms import (
    CarreraEditorForm,
    ConvenioEditorForm,
    InstitutoEditorForm,
    errores_de_filas,
    errores_por_campo,
    ofertas_desde_filas,
    periodos_desde_filas,
    sedes_desde_filas,
)
from apps.catalogo.models import Convenio, Instituto, OfertaSede, Sede
from apps.comunidad import selectors as comunidad_selectors
from apps.comunidad import services as comunidad_services
from apps.interacciones import auditoria as leads_auditoria
from apps.interacciones import services as interacciones_services
from apps.interacciones.models import Lead
from apps.monitoreo import selectors as monitoreo_selectors
from apps.monitoreo import services as monitoreo_services

from .serializers import (
    AccionPublicacionSerializer,
    AccionRespuestaSerializer,
    BorradoPrevistoSerializer,
    CambiosCarreraSerializer,
    CambiosConvenioSerializer,
    CambiosInstitutoSerializer,
    CarreraEditorSerializer,
    CarreraGuardadaSerializer,
    CerrarAlertaSerializer,
    ConvenioEditorSerializer,
    ConvenioGuardadoSerializer,
    ConveniosPanelSerializer,
    FuentesMonitoreoSerializer,
    InstitutoEditorSerializer,
    InstitutoGuardadoSerializer,
    InstitutosPanelSerializer,
    LeadDetalleSerializer,
    LeadsPanelSerializer,
    MensajePanelSerializer,
    ModeracionHechaSerializer,
    ModeracionSerializer,
    MonitoreoSerializer,
    OpcionesEditorConvenioSerializer,
    OpcionesEditorSerializer,
    OpcionesInstitutoSerializer,
    PublicacionCarrerasSerializer,
    PublicarCarrerasSerializer,
    ReenviarLeadsSerializer,
    ResumenPanelSerializer,
    RevisionCatalogoSerializer,
)

ETIQUETA = ["Administración"]


class _EquipoView(APIView):
    permission_classes = [EsEquipo]


class ResumenView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Resumen del panel",
        description="Contadores de las tarjetas del panel. Solo para el "
                    "equipo (`es_equipo`): 401 sin sesión y 403 con otra "
                    "cuenta.",
        responses=ResumenPanelSerializer,
    )
    def get(self, request):
        catalogo = catalogo_selectors.resumen_catalogo()
        catalogo["listas_para_publicar"] = (
            catalogo["borradores"] - catalogo["incompletas"]
        )
        datos = {
            "catalogo": catalogo,
            "alertas": monitoreo_selectors.resumen_alertas(),
            "moderacion": comunidad_selectors.resumen_moderacion(),
        }
        return Response(ResumenPanelSerializer(datos).data)


def _filtros(opciones):
    return [
        {"valor": valor, "etiqueta": etiqueta, "cantidad": cantidad}
        for valor, etiqueta, cantidad in opciones
    ]


def _opciones(opciones):
    return [
        {"valor": valor, "etiqueta": etiqueta}
        for valor, etiqueta in opciones
    ]


class CatalogoView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Revisión del catálogo",
        description="Lo mismo que `/panel/`: contadores y carreras en "
                    "borrador o publicadas (25 por página). Un orden "
                    "desconocido usa `recientes` y una página inexistente, "
                    "la más cercana.",
        parameters=[
            OpenApiParameter(
                "estado", str, enum=list(catalogo_selectors.ESTADOS_PANEL),
                description="Sin este parámetro, todas.",
            ),
            OpenApiParameter("q", str, description="Carrera o instituto."),
            OpenApiParameter(
                "incompletas", str, enum=["1"],
                description="`1`: solo las que tienen datos faltantes.",
            ),
            OpenApiParameter(
                "orden", str, enum=list(catalogo_selectors.ORDEN_PANEL),
            ),
            OpenApiParameter("page", int),
        ],
        responses=RevisionCatalogoSerializer,
    )
    def get(self, request):
        parametros = request.query_params
        datos = catalogo_selectors.pagina_revision(
            estado=parametros.get("estado", ""),
            texto=parametros.get("q", ""),
            solo_incompletas=parametros.get("incompletas") == "1",
            orden=parametros.get("orden", ""),
            pagina=parametros.get("page"),
        )
        pagina = datos["pagina"]
        moderacion = comunidad_selectors.resumen_moderacion()
        return Response(RevisionCatalogoSerializer({
            "resumen": {
                **datos["resumen"],
                "listas_para_publicar": datos["listas_para_publicar"],
            },
            "alertas": monitoreo_selectors.resumen_alertas(),
            "moderacion_por_revisar": moderacion["por_revisar"],
            "estados": _filtros(datos["estados"]),
            "ordenes": [
                {"valor": valor, "etiqueta": etiqueta}
                for valor, etiqueta in catalogo_selectors.OPCIONES_ORDEN_PANEL
            ],
            "orden": datos["orden"],
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "carreras": pagina.object_list,
        }).data)


class PublicarCarrerasView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Publicar carreras revisadas",
        description="Las publica y las marca como verificadas hoy; cada "
                    "cambio queda auditado a nombre de la cuenta. Las que "
                    "tienen datos faltantes no se publican y se avisa cuáles "
                    "son. Con una carrera ya publicada, renueva la fecha de "
                    "verificación.",
        request=PublicarCarrerasSerializer,
        responses=PublicacionCarrerasSerializer,
    )
    def post(self, request):
        entrada = PublicarCarrerasSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        mensajes = catalogo_services.publicar_desde_panel(
            entrada.validated_data["carreras"], admin=request.user
        )
        return Response(PublicacionCarrerasSerializer({
            "mensajes": [
                {"nivel": nivel, "texto": texto} for nivel, texto in mensajes
            ],
        }).data)


CARRERA_INEXISTENTE = OpenApiResponse(
    description="La carrera ya no existe."
)


class _CarreraEquipoView(_EquipoView):
    def carrera(self, pk):
        carrera = catalogo_selectors.carrera_para_editar(pk)
        if carrera is None:
            raise NotFound("Esa carrera ya no existe.")
        return carrera

    def guardada(self, pk, mensaje):
        return Response(CarreraGuardadaSerializer({
            "mensaje": mensaje, "carrera": self.carrera(pk),
        }).data)


class OpcionesEditorView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Opciones del editor de carreras",
        description="Áreas, fuentes ya cargadas, tipos de fuente y "
                    "modalidades.",
        responses=OpcionesEditorSerializer,
    )
    def get(self, request):
        campos = CarreraEditorForm().fields
        return Response(OpcionesEditorSerializer({
            "areas": campos["area"].queryset,
            "fuentes": campos["fuente"].queryset,
            "tipos_fuente": _opciones(
                campos["nueva_fuente_tipo"].choices[1:]
            ),
            "modalidades": _opciones(OfertaSede.Modalidad.choices),
        }).data)


class CarreraView(_CarreraEquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Carrera para editar",
        description="Los datos del editor de `/panel/`, en cualquier estado.",
        responses={200: CarreraEditorSerializer, 404: CARRERA_INEXISTENTE},
    )
    def get(self, request, pk):
        return Response(CarreraEditorSerializer(self.carrera(pk)).data)

    @extend_schema(
        tags=ETIQUETA,
        summary="Guardar una carrera",
        description="Las reglas y los mensajes del editor de `/panel/`. Con "
                    "`publicar`, guarda y publica en una sola operación: si "
                    "hay un error no cambia nada. Cada cambio queda "
                    "auditado. El 400 trae los mensajes por campo; en "
                    "`ofertas` y `periodos`, `{non_field_errors, filas}`, "
                    "con las filas en el orden en que se mandaron.",
        request=CambiosCarreraSerializer(partial=True),
        responses={
            200: CarreraGuardadaSerializer,
            400: OpenApiResponse(description="Errores por campo."),
            404: CARRERA_INEXISTENTE,
        },
    )
    def patch(self, request, pk):
        carrera = self.carrera(pk)
        entrada = CambiosCarreraSerializer(data=request.data, partial=True)
        entrada.is_valid(raise_exception=True)
        cambios = entrada.validated_data
        form = CarreraEditorForm(
            {
                **model_to_dict(carrera, CarreraEditorForm.Meta.fields),
                **cambios,
            },
            instance=carrera,
            quiere_publicar=cambios.get("publicar", False),
        )
        formsets = {
            clave: armar(carrera, cambios[clave])
            for clave, armar in (
                ("ofertas", ofertas_desde_filas),
                ("periodos", periodos_desde_filas),
            )
            if clave in cambios
        }
        errores = errores_por_campo(form)
        for clave, formset in formsets.items():
            if not formset.is_valid():
                errores[clave] = errores_de_filas(formset)
        if errores:
            return Response(errores, status=status.HTTP_400_BAD_REQUEST)
        mensaje = catalogo_services.guardar_desde_editor(
            form, admin=request.user, **formsets
        )
        return self.guardada(pk, mensaje)


class BajaCarreraView(_CarreraEquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Dar de baja una carrera",
        description="Deja de mostrarse en el sitio y en la app; no se borra.",
        request=None,
        responses={200: CarreraGuardadaSerializer, 404: CARRERA_INEXISTENTE},
    )
    def post(self, request, pk):
        mensaje = catalogo_services.dar_de_baja_desde_editor(
            self.carrera(pk), admin=request.user
        )
        return self.guardada(pk, mensaje)


class ModeracionView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Moderación de la comunidad",
        description="Lo mismo que `/panel/moderacion/`: contadores, "
                    "publicaciones del filtro (15 por página, primero las más "
                    "denunciadas) y respuestas en moderación. Un filtro "
                    "desconocido usa `pendientes` y una página inexistente, "
                    "la más cercana.",
        parameters=[
            OpenApiParameter(
                "filtro", str,
                enum=list(comunidad_selectors.FILTROS_MODERACION),
            ),
            OpenApiParameter("page", int),
        ],
        responses=ModeracionSerializer,
    )
    def get(self, request):
        datos = comunidad_selectors.pagina_moderacion(
            request.query_params.get("filtro", ""),
            request.query_params.get("page"),
        )
        pagina = datos["pagina"]
        return Response(ModeracionSerializer({
            "resumen": datos["resumen"],
            "alertas": monitoreo_selectors.resumen_alertas(),
            "filtro": datos["filtro"],
            "filtros": _filtros(datos["filtros"]),
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "publicaciones": pagina.object_list,
            "respuestas": datos["respuestas"],
        }).data)


RESPUESTAS_MODERAR = {
    200: ModeracionHechaSerializer,
    400: OpenApiResponse(description="La acción no es válida."),
    404: OpenApiResponse(description="El elemento ya no existe."),
}


class _ModerarView(_EquipoView):
    """Aplica una acción con el mismo servicio que la web."""

    objeto = None

    def moderar(self, request, pk):
        accion = request.data.get("accion") if hasattr(
            request.data, "get") else None
        try:
            mensaje = comunidad_services.moderar(
                self.objeto, pk, str(accion or ""), admin=request.user
            )
        except ValidationError as error:
            return Response({"detail": error.message},
                            status=status.HTTP_400_BAD_REQUEST)
        if mensaje is None:
            raise NotFound(comunidad_services.ELEMENTO_INEXISTENTE)
        return Response(ModeracionHechaSerializer({"mensaje": mensaje}).data)


class ModerarPublicacionView(_ModerarView):
    objeto = "publicacion"

    @extend_schema(
        tags=ETIQUETA,
        summary="Moderar una publicación",
        description="Publicar, rechazar u ocultar deja atendidas sus "
                    "denuncias. `eliminar` borra también sus respuestas, "
                    "votos y denuncias, y no se puede deshacer.",
        request=AccionPublicacionSerializer,
        responses=RESPUESTAS_MODERAR,
    )
    def post(self, request, pk):
        return self.moderar(request, pk)


class ModerarRespuestaView(_ModerarView):
    objeto = "respuesta"

    @extend_schema(
        tags=ETIQUETA,
        summary="Moderar una respuesta",
        description="`eliminar` no se puede deshacer.",
        request=AccionRespuestaSerializer,
        responses=RESPUESTAS_MODERAR,
    )
    def post(self, request, pk):
        return self.moderar(request, pk)


class MonitoreoView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Monitoreo de fuentes",
        description="Las tarjetas y la bandeja de alertas de "
                    "`/panel/monitoreo/` (15 por página; primero las "
                    "abiertas y, entre ellas, las de prioridad alta). Un "
                    "filtro desconocido usa `abiertas` y una página "
                    "inexistente, la más cercana.",
        parameters=[
            OpenApiParameter(
                "filtro", str,
                enum=list(monitoreo_selectors.FILTROS_ALERTAS),
            ),
            OpenApiParameter("page", int),
        ],
        responses=MonitoreoSerializer,
    )
    def get(self, request):
        datos = monitoreo_selectors.pagina_alertas(
            request.query_params.get("filtro", ""),
            request.query_params.get("page"),
        )
        pagina = datos["pagina"]
        moderacion = comunidad_selectors.resumen_moderacion()
        return Response(MonitoreoSerializer({
            "resumen": monitoreo_selectors.resumen_alertas(),
            "fuentes": monitoreo_selectors.resumen_fuentes(),
            "corrida": monitoreo_selectors.ultima_corrida(),
            "moderacion_por_revisar": moderacion["por_revisar"],
            "filtro": datos["filtro"],
            "filtros": [
                {"valor": valor, "etiqueta": etiqueta}
                for valor, etiqueta in datos["filtros"]
            ],
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "alertas": pagina.object_list,
        }).data)


def _mensaje(mensaje):
    nivel, texto = mensaje
    return Response(
        MensajePanelSerializer({"nivel": nivel, "texto": texto}).data
    )


class CerrarAlertaView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Revisar o descartar una alerta",
        description="No modifica el catálogo: la carrera se actualiza "
                    "aparte. Si otra persona ya la cerró, responde 200 con "
                    "nivel `aviso` y no cambia nada.",
        request=CerrarAlertaSerializer,
        responses={
            200: MensajePanelSerializer,
            400: OpenApiResponse(
                description="La acción no es válida o falta el motivo."
            ),
            404: OpenApiResponse(description="La alerta ya no existe."),
        },
    )
    def post(self, request, pk):
        cuerpo = request.data if hasattr(request.data, "get") else {}
        try:
            mensaje = monitoreo_services.cerrar_desde_panel(
                pk, str(cuerpo.get("accion") or ""), admin=request.user,
                motivo=str(cuerpo.get("motivo") or ""),
            )
        except ValidationError as error:
            return Response({"detail": error.message},
                            status=status.HTTP_400_BAD_REQUEST)
        if mensaje is None:
            raise NotFound(monitoreo_services.ALERTA_INEXISTENTE)
        return _mensaje(mensaje)


class FuentesView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Fuentes vigiladas",
        description="La lista de fuentes de `/panel/monitoreo/` (25 por "
                    "página; primero las que tienen error). Un estado "
                    "desconocido las trae todas y una página inexistente, "
                    "la más cercana.",
        parameters=[
            OpenApiParameter(
                "estado", str,
                enum=list(monitoreo_selectors.ETIQUETAS_ESTADO_FUENTE),
                description="Sin este parámetro, todas.",
            ),
            OpenApiParameter("page", int),
        ],
        responses=FuentesMonitoreoSerializer,
    )
    def get(self, request):
        datos = monitoreo_selectors.pagina_fuentes(
            request.query_params.get("estado", ""),
            request.query_params.get("page"),
        )
        pagina = datos["pagina"]
        return Response(FuentesMonitoreoSerializer({
            "estado": datos["estado"],
            "estados": [
                {"valor": valor, "etiqueta": etiqueta}
                for valor, etiqueta in [("", "Todas"), *datos["estados"]]
            ],
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "fuentes": pagina.object_list,
        }).data)


class ImportarSitiosView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Importar sitios de institutos",
        description="Agrega al monitoreo el sitio web de cada instituto que "
                    "todavía no se vigila. No consulta los sitios.",
        request=None,
        responses=MensajePanelSerializer,
    )
    def post(self, request):
        return _mensaje(monitoreo_services.importar_desde_panel())


class ChequearFuenteView(_EquipoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Chequear una fuente ahora",
        description="Consulta el sitio en el momento, así que puede tardar. "
                    "Si cambió, crea una alerta; nunca modifica el catálogo. "
                    "Si no se pudo acceder, responde 200 con nivel `aviso`.",
        request=None,
        responses={
            200: MensajePanelSerializer,
            404: OpenApiResponse(
                description="La fuente no existe o está excluida."
            ),
        },
    )
    def post(self, request, pk):
        mensaje = monitoreo_services.chequear_desde_panel(
            pk, admin=request.user
        )
        if mensaje is None:
            raise NotFound(monitoreo_services.FUENTE_INEXISTENTE)
        return _mensaje(mensaje)


class _LeadsView(_EquipoView):
    """Son datos personales: pide el mismo permiso que el Django Admin."""

    permission_classes = [EsEquipo, PuedeVerLeads]


class LeadsView(_LeadsView):
    @extend_schema(
        operation_id="admin_leads_list",
        tags=ETIQUETA,
        summary="Solicitudes de información",
        description="Los leads, como en el Django Admin (25 por página). "
                    "Además de ser del equipo, la cuenta necesita el permiso "
                    "`interacciones.view_lead`; si no, 403. Si la persona "
                    "revocó su consentimiento, no se mandan su nombre ni su "
                    "correo.",
        parameters=[
            OpenApiParameter(
                "estado", str, enum=list(Lead.Estado.values),
                description="Sin este parámetro, todas.",
            ),
            OpenApiParameter(
                "q", str, description="Carrera, instituto o correo."
            ),
            OpenApiParameter(
                "orden", str, enum=list(leads_auditoria.ORDENES_LEADS)
            ),
            OpenApiParameter("page", int),
        ],
        responses=LeadsPanelSerializer,
    )
    def get(self, request):
        parametros = request.query_params
        datos = leads_auditoria.pagina_leads(
            estado=parametros.get("estado", ""),
            texto=parametros.get("q", ""),
            orden=parametros.get("orden", ""),
            pagina=parametros.get("page"),
        )
        pagina = datos["pagina"]
        return Response(LeadsPanelSerializer({
            "total": pagina.paginator.count,
            "estado": datos["estado"],
            "estados": [
                {"valor": valor, "etiqueta": etiqueta}
                for valor, etiqueta in datos["estados"]
            ],
            "orden": datos["orden"],
            "ordenes": [
                {"valor": valor, "etiqueta": etiqueta}
                for valor, etiqueta in datos["ordenes"]
            ],
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "leads": pagina.object_list,
        }).data)


class LeadView(_LeadsView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Auditoría de una solicitud",
        description="Solo metadatos: quién escribió, cuándo y si se leyó. "
                    "El texto de los mensajes es privado y nunca se manda.",
        responses={
            200: LeadDetalleSerializer,
            404: OpenApiResponse(description="La solicitud no existe."),
        },
    )
    def get(self, request, pk):
        lead = leads_auditoria.lead_para_auditar(pk)
        if lead is None:
            raise NotFound("Esa solicitud no existe.")
        return Response(LeadDetalleSerializer(
            lead,
            context={"auditoria": leads_auditoria.resumen_auditoria(lead)},
        ).data)


class ReenviarLeadsView(_LeadsView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Reenviar solicitudes",
        description="Manda el correo al instituto de las que están "
                    "pendientes o con error de envío; las demás se ignoran.",
        request=ReenviarLeadsSerializer,
        responses=MensajePanelSerializer,
    )
    def post(self, request):
        entrada = ReenviarLeadsSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        return _mensaje(interacciones_services.reenviar_leads(
            Lead.objects.filter(pk__in=entrada.validated_data["leads"])
        ))


# ---------------------------------------------------------------------
# Institutos y convenios (Django Admin)
# ---------------------------------------------------------------------
ERRORES_POR_CAMPO = OpenApiResponse(description="Errores por campo.")


class _RegistroView(_EquipoView):
    """Base de institutos y convenios: los permisos del Django Admin."""

    permission_classes = [EsEquipo, PermisoDeModelo]
    modelo = None
    serializer_editor = None
    serializer_guardado = None
    buscar = None
    inexistente = ""

    def registro(self, pk):
        registro = type(self).buscar(pk)
        if registro is None:
            raise NotFound(self.inexistente)
        return registro

    def contexto(self):
        usuario = self.request.user
        return {
            "puede_editar": tiene_permiso(usuario, "change", self.modelo),
            "puede_borrar": tiene_permiso(usuario, "delete", self.modelo),
        }

    def detalle(self, pk):
        return Response(self.serializer_editor(
            self.registro(pk), context=self.contexto()
        ).data)

    def guardado(self, pk, mensaje, codigo=status.HTTP_200_OK):
        return Response(
            self.serializer_guardado(
                {
                    "mensaje": mensaje,
                    self.modelo._meta.model_name: self.registro(pk),
                },
                context=self.contexto(),
            ).data,
            status=codigo,
        )

    def lista(self, datos, **extra):
        """Lo común a las dos listas; ``extra`` son sus filtros."""
        pagina = datos["pagina"]
        return {
            "total": pagina.paginator.count,
            "orden": datos["orden"],
            "ordenes": _opciones(datos["ordenes"]),
            "pagina": pagina.number,
            "paginas": pagina.paginator.num_pages,
            "puede_crear": tiene_permiso(
                self.request.user, "add", self.modelo
            ),
            self.modelo._meta.verbose_name_plural: pagina.object_list,
            **extra,
        }

    def borrado(self, pk):
        previsto = catalogo_services.borrado_previsto(
            self.registro(pk), self.request
        )
        return Response(BorradoPrevistoSerializer({
            "se_puede": not previsto.motivo,
            "motivo": previsto.motivo,
            "detalle": [
                {"nombre": nombre, "cantidad": cantidad}
                for nombre, cantidad in previsto.detalle
            ],
        }).data)

    def borrar(self, pk):
        registro = self.registro(pk)
        nombre = str(registro)
        motivo = catalogo_services.borrar_registro(registro, self.request)
        if motivo:
            return Response(
                {"detail": motivo}, status=status.HTTP_409_CONFLICT
            )
        return _mensaje(("exito", f"Se borró «{nombre}»."))


RESPUESTAS_BORRAR = {
    200: MensajePanelSerializer,
    404: OpenApiResponse(description="Ya no existe."),
    409: OpenApiResponse(
        description="No se puede borrar; `detail` dice por qué."
    ),
}


class _InstitutoView(_RegistroView):
    modelo = Instituto
    serializer_editor = InstitutoEditorSerializer
    serializer_guardado = InstitutoGuardadoSerializer
    buscar = staticmethod(catalogo_selectors.instituto_para_editar)
    inexistente = "Ese instituto ya no existe."

    def guardar(self, instituto):
        entrada = CambiosInstitutoSerializer(
            data=self.request.data, partial=True
        )
        entrada.is_valid(raise_exception=True)
        cambios = entrada.validated_data
        es_nuevo = instituto.pk is None
        filas = cambios.pop("sedes", None)
        self.validar_permisos_sedes(filas or [])
        form = InstitutoEditorForm(
            {
                **model_to_dict(instituto, InstitutoEditorForm.Meta.fields),
                **cambios,
            },
            instance=instituto,
        )
        errores = errores_por_campo(form)
        sedes = None
        if filas is not None:
            sedes = sedes_desde_filas(instituto, filas)
            if not sedes.is_valid():
                errores["sedes"] = errores_de_filas(sedes)
        if errores:
            return Response(errores, status=status.HTTP_400_BAD_REQUEST)
        catalogo_services.guardar_instituto(
            form, admin=self.request.user, sedes=sedes
        )
        if es_nuevo:
            return self.guardado(
                instituto.pk, f"«{instituto.nombre}» agregado y auditado.",
                status.HTTP_201_CREATED,
            )
        return self.guardado(instituto.pk, "Cambios guardados y auditados.")

    def validar_permisos_sedes(self, filas):
        """Los permisos de las sedes son aparte, como en el admin."""
        for fila in filas:
            if fila.get("id") is None:
                accion = "add"
            else:
                accion = "delete" if fila.get("quitar") else "change"
            if not tiene_permiso(self.request.user, accion, Sede):
                raise PermissionDenied(
                    "Tu cuenta no tiene permiso para cambiar las sedes."
                )


class InstitutosView(_InstitutoView):
    @extend_schema(
        operation_id="admin_institutos_list",
        tags=ETIQUETA,
        summary="Institutos",
        description="La lista del Django Admin (25 por página). Además de "
                    "ser del equipo, pide el permiso de Django sobre "
                    "institutos; si no, 403.",
        parameters=[
            OpenApiParameter("q", str, description="Nombre, CUE o "
                                                   "CUE-anexo."),
            OpenApiParameter(
                "gestion", str, enum=list(Instituto.Gestion.values)
            ),
            OpenApiParameter(
                "convenio", str, enum=["1", "0"],
                description="Con o sin convenio activo.",
            ),
            OpenApiParameter(
                "orden", str,
                enum=list(catalogo_selectors.ORDENES_INSTITUTOS),
            ),
            OpenApiParameter("page", int),
        ],
        responses=InstitutosPanelSerializer,
    )
    def get(self, request):
        parametros = request.query_params
        datos = catalogo_selectors.pagina_institutos(
            texto=parametros.get("q", ""),
            gestion=parametros.get("gestion", ""),
            convenio=parametros.get("convenio", ""),
            orden=parametros.get("orden", ""),
            pagina=parametros.get("page"),
        )
        return Response(InstitutosPanelSerializer(self.lista(
            datos, gestiones=_opciones(Instituto.Gestion.choices)
        )).data)

    @extend_schema(
        tags=ETIQUETA,
        summary="Agregar un instituto",
        request=CambiosInstitutoSerializer(partial=True),
        responses={201: InstitutoGuardadoSerializer, 400: ERRORES_POR_CAMPO},
    )
    def post(self, request):
        return self.guardar(Instituto())


class OpcionesInstitutoView(_InstitutoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Opciones del editor de institutos",
        responses=OpcionesInstitutoSerializer,
    )
    def get(self, request):
        campos = InstitutoEditorForm().fields
        return Response(OpcionesInstitutoSerializer({
            "gestiones": _opciones(Instituto.Gestion.choices),
            "localidades": catalogo_selectors.localidades(),
            "fuentes": campos["fuente"].queryset,
            "tipos_fuente": _opciones(
                campos["nueva_fuente_tipo"].choices[1:]
            ),
        }).data)


class InstitutoView(_InstitutoView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Instituto para editar",
        responses={200: InstitutoEditorSerializer, 404: OpenApiResponse()},
    )
    def get(self, request, pk):
        return self.detalle(pk)

    @extend_schema(
        tags=ETIQUETA,
        summary="Guardar un instituto",
        description="Siempre pide la fuente del cambio (`fuente` o una "
                    "nueva), que queda en la auditoría. En `sedes` van solo "
                    "las filas nuevas, cambiadas o a quitar. Los errores de "
                    "`sedes` vuelven como `{non_field_errors, filas}`.",
        request=CambiosInstitutoSerializer(partial=True),
        responses={
            200: InstitutoGuardadoSerializer, 400: ERRORES_POR_CAMPO,
            404: OpenApiResponse(),
        },
    )
    def patch(self, request, pk):
        return self.guardar(self.registro(pk))

    @extend_schema(
        tags=ETIQUETA, summary="Borrar un instituto",
        responses=RESPUESTAS_BORRAR,
    )
    def delete(self, request, pk):
        return self.borrar(pk)


class BorradoInstitutoView(_InstitutoView):
    @extend_schema(
        tags=ETIQUETA, summary="Qué se borraría con el instituto",
        responses=BorradoPrevistoSerializer,
    )
    def get(self, request, pk):
        return self.borrado(pk)


def _opciones_convenio():
    return {
        "tipos": _opciones(Convenio.Tipo.choices),
        "estados": _opciones(Convenio.Estado.choices),
        "planes": _opciones(Convenio.Plan.choices),
        "estados_suscripcion": _opciones(Convenio.EstadoSuscripcion.choices),
    }


class _ConvenioView(_RegistroView):
    modelo = Convenio
    serializer_editor = ConvenioEditorSerializer
    serializer_guardado = ConvenioGuardadoSerializer
    buscar = staticmethod(catalogo_selectors.convenio_para_editar)
    inexistente = "Ese convenio ya no existe."

    def guardar(self, convenio):
        entrada = CambiosConvenioSerializer(
            data=self.request.data, partial=True
        )
        entrada.is_valid(raise_exception=True)
        es_nuevo = convenio.pk is None
        form = ConvenioEditorForm(
            {
                **model_to_dict(convenio, ConvenioEditorForm.Meta.fields),
                **entrada.validated_data,
            },
            instance=convenio,
        )
        if not form.is_valid():
            return Response(
                errores_por_campo(form), status=status.HTTP_400_BAD_REQUEST
            )
        catalogo_services.guardar_convenio(form, admin=self.request.user)
        if es_nuevo:
            return self.guardado(
                convenio.pk, "Convenio agregado y auditado.",
                status.HTTP_201_CREATED,
            )
        return self.guardado(convenio.pk, "Cambios guardados y auditados.")


class ConveniosView(_ConvenioView):
    @extend_schema(
        operation_id="admin_convenios_list",
        tags=ETIQUETA,
        summary="Convenios",
        description="La lista del Django Admin (25 por página). Pide el "
                    "permiso de Django sobre convenios; si no, 403.",
        parameters=[
            OpenApiParameter(
                "q", str, description="Instituto o correo de contacto."
            ),
            OpenApiParameter("tipo", str, enum=list(Convenio.Tipo.values)),
            OpenApiParameter(
                "estado", str, enum=list(Convenio.Estado.values)
            ),
            OpenApiParameter("plan", str, enum=list(Convenio.Plan.values)),
            OpenApiParameter(
                "suscripcion", str,
                enum=list(Convenio.EstadoSuscripcion.values),
            ),
            OpenApiParameter(
                "cancela", str, enum=["1", "0"],
                description="Si pasa al Básico al vencer.",
            ),
            OpenApiParameter(
                "orden", str,
                enum=list(catalogo_selectors.ORDENES_CONVENIOS),
            ),
            OpenApiParameter("page", int),
        ],
        responses=ConveniosPanelSerializer,
    )
    def get(self, request):
        parametros = request.query_params
        datos = catalogo_selectors.pagina_convenios(
            texto=parametros.get("q", ""),
            pagina=parametros.get("page"),
            **{
                clave: parametros.get(clave, "")
                for clave in (
                    "tipo", "estado", "plan", "suscripcion", "cancela",
                    "orden",
                )
            },
        )
        return Response(ConveniosPanelSerializer(
            self.lista(datos, **_opciones_convenio())
        ).data)

    @extend_schema(
        tags=ETIQUETA,
        summary="Agregar un convenio",
        request=CambiosConvenioSerializer(partial=True),
        responses={201: ConvenioGuardadoSerializer, 400: ERRORES_POR_CAMPO},
    )
    def post(self, request):
        return self.guardar(Convenio())


class OpcionesConvenioView(_ConvenioView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Opciones del editor de convenios",
        responses=OpcionesEditorConvenioSerializer,
    )
    def get(self, request):
        return Response(OpcionesEditorConvenioSerializer({
            **_opciones_convenio(),
            "institutos": catalogo_selectors.institutos_para_resenas(),
        }).data)


class ConvenioView(_ConvenioView):
    @extend_schema(
        tags=ETIQUETA,
        summary="Convenio para editar",
        responses={200: ConvenioEditorSerializer, 404: OpenApiResponse()},
    )
    def get(self, request, pk):
        return self.detalle(pk)

    @extend_schema(
        tags=ETIQUETA,
        summary="Guardar un convenio",
        description="Cada cambio queda auditado.",
        request=CambiosConvenioSerializer(partial=True),
        responses={
            200: ConvenioGuardadoSerializer, 400: ERRORES_POR_CAMPO,
            404: OpenApiResponse(),
        },
    )
    def patch(self, request, pk):
        return self.guardar(self.registro(pk))

    @extend_schema(
        tags=ETIQUETA, summary="Borrar un convenio",
        responses=RESPUESTAS_BORRAR,
    )
    def delete(self, request, pk):
        return self.borrar(pk)


class BorradoConvenioView(_ConvenioView):
    @extend_schema(
        tags=ETIQUETA, summary="Qué se borraría con el convenio",
        responses=BorradoPrevistoSerializer,
    )
    def get(self, request, pk):
        return self.borrado(pk)
