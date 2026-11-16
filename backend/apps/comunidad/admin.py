"""Django Admin de la comunidad: moderación de publicaciones, respuestas
y denuncias (Sección 6.2: revisión humana en hasta 72 h).

Las administradoras pueden aprobar, rechazar, ocultar y eliminar. Eliminar
siempre pasa por la pantalla de confirmación de Django, que lista lo que se
borra en cascada (respuestas, votos y denuncias de la publicación).
"""
from django.contrib import admin, messages
from django.db.models import Count, Q

from apps.catalogo.admin import insignia

from . import services
from .models import Denuncia, Publicacion, Respuesta

VARIANTE_ESTADO = {
    Publicacion.Estado.PENDIENTE: "aviso",
    Publicacion.Estado.PUBLICADA: "publicada",
    Publicacion.Estado.RECHAZADA: "borrador",
    Publicacion.Estado.OCULTA: "alta",
}


def _es_administradora(usuario):
    return usuario.is_active and (
        usuario.is_superuser
        or (usuario.is_staff and usuario.es_administradora)
    )


class ModeracionAdminMixin:
    """Borrado habilitado para el equipo y acciones con nombres claros."""

    list_per_page = 50

    def has_delete_permission(self, request, obj=None):
        if _es_administradora(request.user):
            return True
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        acciones = super().get_actions(request)
        # La acción de Django se llama "Eliminar <modelo> seleccionado/s":
        # se renombra y se deja al final del desplegable.
        borrar = acciones.pop("delete_selected", None)
        if borrar:
            funcion, nombre, _ = borrar
            acciones[nombre] = (
                funcion, nombre, "Eliminar seleccionadas (pide confirmación)"
            )
        return acciones


# ---------------------------------------------------------------------
# Publicaciones
# ---------------------------------------------------------------------
class RespuestaInline(admin.TabularInline):
    model = Respuesta
    extra = 0
    fields = ("autor", "relacion", "texto", "estado", "creada_en")
    readonly_fields = ("autor", "relacion", "texto", "creada_en")
    can_delete = True


@admin.register(Publicacion)
class PublicacionAdmin(ModeracionAdminMixin, admin.ModelAdmin):
    list_display = (
        "titulo", "tipo", "categoria", "instituto", "estado_insignia",
        "denuncias_pendientes", "creada_en",
    )
    list_display_links = ("titulo",)
    list_filter = ("estado", "tipo", "categoria")
    search_fields = ("titulo", "texto", "instituto__nombre")
    date_hierarchy = "creada_en"
    readonly_fields = ("autor", "creada_en", "moderada_por", "moderada_en")
    inlines = (RespuestaInline,)
    actions = ("accion_aprobar", "accion_rechazar", "accion_ocultar")

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            "instituto"
        ).annotate(
            pendientes=Count(
                "denuncias", filter=Q(denuncias__revisada=False)
            )
        )

    @admin.display(description="estado", ordering="estado")
    def estado_insignia(self, obj):
        return insignia(obj.get_estado_display(), VARIANTE_ESTADO[obj.estado])

    @admin.display(description="denuncias", ordering="pendientes")
    def denuncias_pendientes(self, obj):
        if obj.pendientes:
            return insignia(f"{obj.pendientes} sin revisar", "alta")
        return "—"

    @admin.action(description="Aprobar y publicar", permissions=("change",))
    def accion_aprobar(self, request, queryset):
        cantidad = services.moderar_publicaciones(
            queryset, admin=request.user, aprobar=True
        )
        self.message_user(request, f"{cantidad} publicación(es) publicada(s).",
                          messages.SUCCESS)

    @admin.action(description="Rechazar", permissions=("change",))
    def accion_rechazar(self, request, queryset):
        cantidad = services.moderar_publicaciones(
            queryset, admin=request.user, aprobar=False
        )
        self.message_user(request, f"{cantidad} publicación(es) rechazada(s).",
                          messages.SUCCESS)

    @admin.action(description="Ocultar (sin borrar)", permissions=("change",))
    def accion_ocultar(self, request, queryset):
        cantidad = queryset.update(estado=Publicacion.Estado.OCULTA)
        self.message_user(request, f"{cantidad} publicación(es) oculta(s).",
                          messages.SUCCESS)


# ---------------------------------------------------------------------
# Respuestas
# ---------------------------------------------------------------------
@admin.register(Respuesta)
class RespuestaAdmin(ModeracionAdminMixin, admin.ModelAdmin):
    list_display = ("resumen", "publicacion", "relacion", "estado_insignia",
                    "creada_en")
    list_filter = ("estado",)
    search_fields = ("texto", "publicacion__titulo")
    readonly_fields = ("publicacion", "autor", "creada_en")
    list_select_related = ("publicacion",)
    actions = ("accion_aprobar", "accion_rechazar")

    @admin.display(description="respuesta")
    def resumen(self, obj):
        return (obj.texto[:60] + "…") if len(obj.texto) > 60 else obj.texto

    @admin.display(description="estado", ordering="estado")
    def estado_insignia(self, obj):
        return insignia(obj.get_estado_display(), VARIANTE_ESTADO[obj.estado])

    @admin.action(description="Aprobar y publicar", permissions=("change",))
    def accion_aprobar(self, request, queryset):
        cantidad = services.moderar_respuestas(queryset, aprobar=True)
        self.message_user(request, f"{cantidad} respuesta(s) publicada(s).",
                          messages.SUCCESS)

    @admin.action(description="Rechazar", permissions=("change",))
    def accion_rechazar(self, request, queryset):
        cantidad = services.moderar_respuestas(queryset, aprobar=False)
        self.message_user(request, f"{cantidad} respuesta(s) rechazada(s).",
                          messages.SUCCESS)


# ---------------------------------------------------------------------
# Denuncias
# ---------------------------------------------------------------------
@admin.register(Denuncia)
class DenunciaAdmin(ModeracionAdminMixin, admin.ModelAdmin):
    list_display = ("publicacion", "motivo", "revisada", "creada_en")
    list_filter = ("revisada",)
    search_fields = ("motivo", "publicacion__titulo")
    readonly_fields = ("publicacion", "usuario", "motivo", "creada_en")
    list_select_related = ("publicacion",)
    actions = ("accion_marcar_revisadas", "accion_ocultar_publicacion")

    def has_add_permission(self, request):
        return False

    @admin.action(description="Marcar como revisadas",
                  permissions=("change",))
    def accion_marcar_revisadas(self, request, queryset):
        cantidad = queryset.update(revisada=True)
        self.message_user(request, f"{cantidad} denuncia(s) revisada(s).",
                          messages.SUCCESS)

    @admin.action(description="Ocultar la publicación denunciada",
                  permissions=("change",))
    def accion_ocultar_publicacion(self, request, queryset):
        ids = set(queryset.values_list("publicacion_id", flat=True))
        cantidad = Publicacion.objects.filter(pk__in=ids).update(
            estado=Publicacion.Estado.OCULTA
        )
        queryset.update(revisada=True)
        self.message_user(
            request,
            f"{cantidad} publicación(es) oculta(s); denuncias revisadas.",
            messages.SUCCESS,
        )
