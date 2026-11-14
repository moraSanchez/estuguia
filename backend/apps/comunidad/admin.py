"""Django Admin de la comunidad: moderación de publicaciones, respuestas
y denuncias (Sección 6.2: revisión humana en hasta 72 h)."""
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


class RespuestaInline(admin.TabularInline):
    model = Respuesta
    extra = 0
    fields = ("autor", "relacion", "texto", "estado", "creada_en")
    readonly_fields = ("autor", "relacion", "texto", "creada_en")


@admin.register(Publicacion)
class PublicacionAdmin(admin.ModelAdmin):
    list_display = (
        "titulo", "tipo", "categoria", "instituto", "estado_insignia",
        "denuncias_pendientes", "creada_en",
    )
    list_filter = ("estado", "tipo", "categoria")
    search_fields = ("titulo", "texto", "instituto__nombre")
    readonly_fields = ("autor", "creada_en", "moderada_por", "moderada_en")
    inlines = (RespuestaInline,)
    actions = ("accion_aprobar", "accion_rechazar")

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
        return obj.pendientes

    @admin.action(description="Aprobar y publicar", permissions=("change",))
    def accion_aprobar(self, request, queryset):
        cantidad = services.moderar_publicaciones(
            queryset, admin=request.user, aprobar=True
        )
        self.message_user(request, f"{cantidad} publicada(s).",
                          messages.SUCCESS)

    @admin.action(description="Rechazar", permissions=("change",))
    def accion_rechazar(self, request, queryset):
        cantidad = services.moderar_publicaciones(
            queryset, admin=request.user, aprobar=False
        )
        self.message_user(request, f"{cantidad} rechazada(s).",
                          messages.SUCCESS)


@admin.register(Respuesta)
class RespuestaAdmin(admin.ModelAdmin):
    list_display = ("publicacion", "relacion", "estado", "creada_en")
    list_filter = ("estado",)
    search_fields = ("texto", "publicacion__titulo")
    readonly_fields = ("publicacion", "autor", "creada_en")
    actions = ("accion_aprobar", "accion_rechazar")

    @admin.action(description="Aprobar y publicar", permissions=("change",))
    def accion_aprobar(self, request, queryset):
        cantidad = services.moderar_respuestas(queryset, aprobar=True)
        self.message_user(request, f"{cantidad} publicada(s).",
                          messages.SUCCESS)

    @admin.action(description="Rechazar", permissions=("change",))
    def accion_rechazar(self, request, queryset):
        cantidad = services.moderar_respuestas(queryset, aprobar=False)
        self.message_user(request, f"{cantidad} rechazada(s).",
                          messages.SUCCESS)


@admin.register(Denuncia)
class DenunciaAdmin(admin.ModelAdmin):
    list_display = ("publicacion", "motivo", "revisada", "creada_en")
    list_filter = ("revisada",)
    readonly_fields = ("publicacion", "usuario", "motivo", "creada_en")

    def has_add_permission(self, request):
        return False
