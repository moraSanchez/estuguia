"""Django Admin de la app catalogo (RF14, RF15, RF18, RF19).

- Institutos con sus sedes (inline) y fuente obligatoria del cambio.
- Carreras con sus ofertas por sede y períodos de inscripción (inlines).
- Toda alta, modificación y baja queda en ``Auditoria``.
- Las carreras se publican o se dan de baja solo con las acciones del
  listado, que actualizan ``verificado_en`` y quedan auditadas.
"""
from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.urls import reverse
from django.utils.html import format_html

from apps.trazabilidad.admin_mixins import (
    AuditoriaAdminMixin,
    FuenteCambioFormMixin,
)

from . import services
from .models import (
    AreaEstudio,
    Carrera,
    Convenio,
    Instituto,
    Localidad,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)


def insignia(texto, variante):
    """Etiqueta de color con el estilo del sitio (ver estuguia_admin.css)."""
    return format_html(
        '<span class="eg-insignia eg-insignia--{}">{}</span>',
        variante, texto,
    )


# ---------------------------------------------------------------------
# Tablas de referencia
# ---------------------------------------------------------------------
@admin.register(Localidad)
class LocalidadAdmin(admin.ModelAdmin):
    list_display = ("nombre", "partido", "provincia")
    list_filter = ("provincia",)
    search_fields = ("nombre", "partido")


@admin.register(AreaEstudio)
class AreaEstudioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "codigo_riasec")
    search_fields = ("nombre", "codigo_riasec")


# ---------------------------------------------------------------------
# Instituto + sedes
# ---------------------------------------------------------------------
class SedeInline(admin.StackedInline):
    model = Sede
    extra = 0
    autocomplete_fields = ("localidad",)
    fields = ("direccion", "localidad", ("lat", "lng"), "cueanexo")


class InstitutoAdminForm(FuenteCambioFormMixin, forms.ModelForm):
    class Meta:
        model = Instituto
        fields = "__all__"

    def clean_redes_sociales(self):
        # Si se vacía el campo, el formulario devuelve None y la columna
        # no admite nulos: se guarda como objeto vacío.
        return self.cleaned_data.get("redes_sociales") or {}


@admin.register(Instituto)
class InstitutoAdmin(AuditoriaAdminMixin, admin.ModelAdmin):
    form = InstitutoAdminForm
    inlines = (SedeInline,)
    list_display = (
        "nombre", "gestion", "cue", "convenio_activo", "verificado_en",
    )
    list_filter = ("gestion", "convenio_activo")
    search_fields = ("nombre", "cue", "sedes__cueanexo")
    fieldsets = (
        (None, {"fields": ("nombre", ("cue", "gestion"), "sitio_web")}),
        (
            "Canales oficiales de contacto (se muestran en la ficha)",
            {"fields": (("email_contacto", "telefono"), "redes_sociales")},
        ),
        (
            "Convenio y verificación",
            {"fields": ("convenio_activo", "verificado_en")},
        ),
        ("Trazabilidad", {"fields": ("fuente_cambio",)}),
    )


@admin.register(Sede)
class SedeAdmin(admin.ModelAdmin):
    """Solo para el buscador de sedes en las ofertas de una carrera.

    Las sedes se cargan y editan desde su instituto (inline), donde se
    exige la fuente del cambio. No aparece en el índice del panel.
    """

    search_fields = (
        "direccion", "instituto__nombre", "localidad__nombre", "cueanexo",
    )

    def get_model_perms(self, request):
        return {}

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ---------------------------------------------------------------------
# Carrera + ofertas por sede + períodos de inscripción
# ---------------------------------------------------------------------
class OfertaSedeFormSet(forms.BaseInlineFormSet):
    """Valida que cada sede pertenezca al instituto de la carrera."""

    def clean(self):
        super().clean()
        instituto_id = self.instance.instituto_id
        if instituto_id is None:
            return
        for form in self.forms:
            datos = getattr(form, "cleaned_data", None) or {}
            sede = datos.get("sede")
            if datos.get("DELETE") or sede is None:
                continue
            if sede.instituto_id != instituto_id:
                raise ValidationError(
                    f"La sede «{sede.direccion}» no pertenece al instituto "
                    "de la carrera."
                )


class DatosCompletosFilter(admin.SimpleListFilter):
    """Filtra las carreras que todavía no se pueden publicar."""

    title = "datos para publicar"
    parameter_name = "completa"

    def lookups(self, request, model_admin):
        return (("no", "Faltan datos"), ("si", "Completas"))

    def queryset(self, request, queryset):
        incompletas = (
            Q(area__isnull=True) | Q(duracion_anios__isnull=True)
            | Q(titulo="")
        )
        if self.value() == "no":
            return queryset.filter(incompletas)
        if self.value() == "si":
            return queryset.exclude(incompletas)
        return queryset


class OfertaSedeInline(admin.TabularInline):
    model = OfertaSede
    formset = OfertaSedeFormSet
    extra = 0
    autocomplete_fields = ("sede",)
    fields = ("sede", "modalidad", "turnos")


class PeriodoInscripcionInline(admin.TabularInline):
    model = PeriodoInscripcion
    extra = 0
    autocomplete_fields = ("fuente",)
    fields = ("ciclo_lectivo", "fecha_inicio", "fecha_fin", "fuente")


@admin.register(Carrera)
class CarreraAdmin(AuditoriaAdminMixin, admin.ModelAdmin):
    inlines = (OfertaSedeInline, PeriodoInscripcionInline)
    list_display = (
        "nombre", "instituto", "area", "estado_insignia",
        "verificado_en", "pendiente_insignia",
    )
    list_filter = (
        "estado", DatosCompletosFilter, "area", "instituto__gestion",
        "ofertas__modalidad",
    )
    search_fields = ("nombre", "titulo", "instituto__nombre")
    list_select_related = ("instituto", "area")
    autocomplete_fields = ("instituto", "fuente")
    readonly_fields = ("estado", "verificado_en")
    actions = ("accion_publicar", "accion_dar_de_baja")
    fieldsets = (
        (None, {"fields": ("instituto", "area", "nombre", "titulo")}),
        ("Detalle", {"fields": ("duracion_anios", "requisitos")}),
        (
            "Fuente y publicación",
            {
                "fields": ("fuente", ("estado", "verificado_en")),
                "description": (
                    "La carrera se crea como borrador. Para publicarla o "
                    "darla de baja, usá las acciones del listado: así se "
                    "actualiza la fecha de verificación y queda auditado."
                ),
            },
        ),
    )

    @admin.display(description="estado", ordering="estado")
    def estado_insignia(self, obj):
        return insignia(obj.get_estado_display(), obj.estado)

    @admin.display(description="verificación", ordering="verificado_en")
    def pendiente_insignia(self, obj):
        if obj.campos_faltantes_para_publicar():
            return insignia("Faltan datos para publicar", "aviso")
        if obj.pendiente_de_actualizacion:
            return insignia("Pendiente de actualización", "aviso")
        return insignia("Al día", "ok")

    @admin.action(
        description="Publicar y marcar como verificadas hoy",
        permissions=("change",),
    )
    def accion_publicar(self, request, queryset):
        resultado = services.publicar_carreras(queryset, admin=request.user)
        if resultado.publicadas:
            self.message_user(
                request,
                f"{resultado.publicadas} carrera(s) publicada(s) y "
                "verificada(s) hoy.",
                messages.SUCCESS,
            )
        for carrera, faltantes in resultado.incompletas:
            self.message_user(
                request,
                f"No se publicó «{carrera.nombre}» ({carrera.instituto}): "
                f"falta {', '.join(faltantes)}.",
                messages.WARNING,
            )

    @admin.action(
        description="Dar de baja las carreras seleccionadas",
        permissions=("change",),
    )
    def accion_dar_de_baja(self, request, queryset):
        cantidad = services.dar_de_baja_carreras(
            queryset, admin=request.user
        )
        self.message_user(
            request, f"{cantidad} carrera(s) dada(s) de baja.",
            messages.SUCCESS,
        )


# ---------------------------------------------------------------------
# Convenios (RF19)
# ---------------------------------------------------------------------
@admin.register(Convenio)
class ConvenioAdmin(AuditoriaAdminMixin, admin.ModelAdmin):
    list_display = (
        "instituto", "tipo", "estado", "fecha_inicio", "plan",
        "estado_suscripcion", "suscripcion_vence",
    )
    list_filter = (
        "tipo", "estado", "plan", "estado_suscripcion", "cancelar_al_vencer",
    )
    search_fields = ("instituto__nombre", "email_contacto")
    autocomplete_fields = ("instituto",)
    readonly_fields = ("pagos_mercadopago", "cancelacion_solicitada_en")
    fieldsets = (
        (None, {
            "fields": (
                "instituto", "tipo", "email_contacto", "fecha_inicio",
                "estado",
            ),
        }),
        ("Suscripción institucional", {
            "description": (
                "Se actualiza sola con los pagos aprobados de Mercado "
                "Pago. Un cambio manual queda en la auditoría."
            ),
            "fields": (
                "plan", "estado_suscripcion", "suscripcion_inicio",
                "suscripcion_vence", "cancelar_al_vencer",
                "cancelacion_solicitada_en", "pagos_mercadopago",
            ),
        }),
    )

    @admin.display(description="Pagos con Mercado Pago")
    def pagos_mercadopago(self, obj):
        if obj is None or obj.pk is None:
            return "—"
        pagos = obj.pagos.all()
        if not pagos:
            return "Sin pagos registrados."
        aprobados = sum(
            1 for pago in pagos if pago.estado == pago.Estado.APPROVED
        )
        url = (
            reverse("admin:suscripciones_pagosuscripcion_changelist")
            + f"?convenio__id__exact={obj.pk}"
        )
        return format_html(
            '<a href="{}">Ver {} pago(s)</a> · {} aprobado(s)',
            url, len(pagos), aprobados,
        )
