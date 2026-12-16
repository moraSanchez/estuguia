"""Django Admin de la comunidad: moderación de publicaciones, respuestas
y denuncias (Sección 6.2: revisión humana en hasta 72 h).

Cada fila del listado tiene botones directos (columna "Acciones"). Los de
moderación envían el formulario del listado a una URL propia con
``formaction``: así viajan por POST con el token CSRF del admin, sin JS.
"Eliminar" lleva a la pantalla de confirmación de Django, que lista lo que
se borra en cascada (respuestas, votos y denuncias de la publicación).
"""
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils.html import format_html, format_html_join
from django.utils.http import url_has_allowed_host_and_scheme

from apps.catalogo.admin import insignia

from . import services
from .models import Denuncia, DenunciaRespuesta, Publicacion, Respuesta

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
    """Borrado para el equipo, acciones con nombres claros y botones por
    fila.

    Cada admin define ``acciones_fila``: {clave: (etiqueta, variante)} y el
    método ``aplicar_accion_fila(request, obj, clave)``, que devuelve el
    mensaje para la administradora.
    """

    list_per_page = 50
    acciones_fila = {}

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

    # -- Botones por fila -------------------------------------------------
    def _nombre_url(self, sufijo):
        opts = self.model._meta
        return f"{opts.app_label}_{opts.model_name}_{sufijo}"

    def get_urls(self):
        propias = [
            path(
                "<int:pk>/moderar/<str:accion>/",
                self.admin_site.admin_view(self.vista_accion_fila),
                name=self._nombre_url("moderar"),
            ),
        ]
        return propias + super().get_urls()

    def acciones_disponibles(self, obj):
        """Claves de ``acciones_fila`` que tienen sentido para ``obj``."""
        return list(self.acciones_fila)

    @admin.display(description="acciones")
    def acciones(self, obj):
        botones = [
            (
                reverse(
                    f"admin:{self._nombre_url('moderar')}",
                    args=[obj.pk, clave],
                ),
                self.acciones_fila[clave][1],
                self.acciones_fila[clave][0],
            )
            for clave in self.acciones_disponibles(obj)
        ]
        html = format_html_join(
            "",
            '<button type="submit" formaction="{}" formnovalidate '
            'class="eg-pill eg-pill--{}">{}</button>',
            botones,
        )
        borrar = reverse(
            f"admin:{self._nombre_url('delete')}", args=[obj.pk]
        )
        return format_html(
            '<div class="eg-acciones-fila">{}<a href="{}" '
            'class="eg-pill eg-pill--peligro">Eliminar</a></div>',
            html, borrar,
        )

    def vista_accion_fila(self, request, pk, accion):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        obj = get_object_or_404(self.model, pk=pk)
        if accion not in self.acciones_fila:
            raise PermissionDenied
        if not self.has_change_permission(request, obj):
            raise PermissionDenied
        mensaje = self.aplicar_accion_fila(request, obj, accion)
        self.message_user(request, mensaje, messages.SUCCESS)
        return redirect(self._volver(request))

    def _volver(self, request):
        """Vuelve al listado con los mismos filtros (si es seguro)."""
        destino = request.META.get("HTTP_REFERER", "")
        if destino and url_has_allowed_host_and_scheme(
            destino, allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return destino
        return reverse(f"admin:{self._nombre_url('changelist')}")

    def _uno(self, obj):
        return self.model.objects.filter(pk=obj.pk)


# ---------------------------------------------------------------------
# Publicaciones
# ---------------------------------------------------------------------
class RespuestaInline(admin.TabularInline):
    model = Respuesta
    extra = 0
    fields = ("autor", "relacion", "texto", "estado", "creada_en")
    readonly_fields = ("autor", "relacion", "texto", "creada_en")


@admin.register(Publicacion)
class PublicacionAdmin(ModeracionAdminMixin, admin.ModelAdmin):
    list_display = (
        "titulo", "tipo", "categoria", "instituto", "estado_insignia",
        "denuncias_pendientes", "creada_en", "acciones",
    )
    list_display_links = ("titulo",)
    list_filter = ("estado", "tipo", "categoria")
    search_fields = (
        "titulo", "texto", "instituto__nombre", "carrera__nombre",
    )
    autocomplete_fields = ("carrera",)
    date_hierarchy = "creada_en"
    readonly_fields = ("autor", "creada_en", "moderada_por", "moderada_en")
    inlines = (RespuestaInline,)
    actions = ("accion_aprobar", "accion_rechazar", "accion_ocultar")
    acciones_fila = {
        "aprobar": ("Aprobar", "ok"),
        "rechazar": ("Rechazar", "neutro"),
    }

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            "instituto"
        ).annotate(
            pendientes=Count(
                "denuncias", filter=Q(denuncias__revisada=False)
            )
        )

    def acciones_disponibles(self, obj):
        disponibles = []
        if obj.estado != Publicacion.Estado.PUBLICADA:
            disponibles.append("aprobar")
        if obj.estado != Publicacion.Estado.RECHAZADA:
            disponibles.append("rechazar")
        return disponibles

    def aplicar_accion_fila(self, request, obj, accion):
        services.moderar_publicaciones(
            self._uno(obj), admin=request.user, aprobar=accion == "aprobar"
        )
        hecho = "publicada" if accion == "aprobar" else "rechazada"
        return f"«{obj.titulo}» {hecho}."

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
        cantidad = services.ocultar_publicaciones(
            queryset, admin=request.user
        )
        self.message_user(request, f"{cantidad} publicación(es) oculta(s).",
                          messages.SUCCESS)


# ---------------------------------------------------------------------
# Respuestas
# ---------------------------------------------------------------------
class DenunciaRespuestaInline(admin.TabularInline):
    model = DenunciaRespuesta
    extra = 0
    can_delete = False
    fields = ("usuario", "motivo", "creada_en", "revisada")
    readonly_fields = ("usuario", "motivo", "creada_en", "revisada")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Respuesta)
class RespuestaAdmin(ModeracionAdminMixin, admin.ModelAdmin):
    list_display = ("resumen", "publicacion", "relacion", "estado_insignia",
                    "creada_en", "acciones")
    list_filter = ("estado",)
    search_fields = ("texto", "publicacion__titulo")
    readonly_fields = ("publicacion", "autor", "creada_en")
    list_select_related = ("publicacion",)
    inlines = (DenunciaRespuestaInline,)
    actions = ("accion_aprobar", "accion_rechazar")
    acciones_fila = {
        "aprobar": ("Aprobar", "ok"),
        "rechazar": ("Rechazar", "neutro"),
    }

    def acciones_disponibles(self, obj):
        disponibles = []
        if obj.estado != Respuesta.Estado.PUBLICADA:
            disponibles.append("aprobar")
        if obj.estado != Respuesta.Estado.RECHAZADA:
            disponibles.append("rechazar")
        return disponibles

    def aplicar_accion_fila(self, request, obj, accion):
        services.moderar_respuestas(
            self._uno(obj), aprobar=accion == "aprobar"
        )
        return ("Respuesta publicada." if accion == "aprobar"
                else "Respuesta rechazada.")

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
    list_display = ("publicacion", "motivo", "revisada", "creada_en",
                    "acciones")
    list_filter = ("revisada",)
    search_fields = ("motivo", "publicacion__titulo")
    readonly_fields = ("publicacion", "usuario", "motivo", "creada_en")
    list_select_related = ("publicacion",)
    actions = ("accion_marcar_revisadas", "accion_ocultar_publicacion")
    # Aprobar la denuncia = ocultar la publicación; rechazarla = desestimar.
    acciones_fila = {
        "ocultar": ("Ocultar publicación", "ok"),
        "desestimar": ("Desestimar", "neutro"),
    }

    def has_add_permission(self, request):
        return False

    def acciones_disponibles(self, obj):
        disponibles = []
        if obj.publicacion.estado != Publicacion.Estado.OCULTA:
            disponibles.append("ocultar")
        if not obj.revisada:
            disponibles.append("desestimar")
        return disponibles

    def aplicar_accion_fila(self, request, obj, accion):
        if accion == "ocultar":
            services.ocultar_publicaciones(
                Publicacion.objects.filter(pk=obj.publicacion_id),
                admin=request.user,
            )
            return f"«{obj.publicacion}» quedó oculta; denuncias revisadas."
        services.desestimar_denuncias(self._uno(obj))
        return "Denuncia desestimada: la publicación no cambia."

    @admin.action(description="Marcar como revisadas (desestimar)",
                  permissions=("change",))
    def accion_marcar_revisadas(self, request, queryset):
        cantidad = services.desestimar_denuncias(queryset)
        self.message_user(request, f"{cantidad} denuncia(s) revisada(s).",
                          messages.SUCCESS)

    @admin.action(description="Ocultar la publicación denunciada",
                  permissions=("change",))
    def accion_ocultar_publicacion(self, request, queryset):
        ids = set(queryset.values_list("publicacion_id", flat=True))
        cantidad = services.ocultar_publicaciones(
            Publicacion.objects.filter(pk__in=ids), admin=request.user
        )
        self.message_user(
            request,
            f"{cantidad} publicación(es) oculta(s); denuncias revisadas.",
            messages.SUCCESS,
        )
