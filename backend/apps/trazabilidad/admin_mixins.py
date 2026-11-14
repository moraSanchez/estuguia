"""Auditoría automática para los ``ModelAdmin`` del panel (RF15).

``AuditoriaAdminMixin`` registra en ``Auditoria`` cada alta, modificación y
baja hecha desde Django Admin, incluidas las de los inlines.

La fuente de cada registro se resuelve así:

1. El campo ``fuente_cambio`` del formulario, si existe (modelos que no
   tienen fuente propia en el DER, como Instituto y Sede).
2. El campo ``fuente`` del propio registro (Carrera, PeriodoInscripcion).
3. La fuente del formulario padre, para los inlines sin fuente propia.
"""
from django import forms
from django.contrib import admin
from django.contrib.admin.widgets import RelatedFieldWidgetWrapper

from .models import Auditoria, FuenteDato
from .services import instantanea_desde_db, registrar_baja, registrar_cambios

CAMPO_FUENTE_CAMBIO = "fuente_cambio"


def fuente_propia(instancia):
    """Devuelve el ``FuenteDato`` del registro, si el modelo lo tiene."""
    fuente = getattr(instancia, "fuente", None)
    return fuente if isinstance(fuente, FuenteDato) else None


class FuenteCambioFormMixin(forms.Form):
    """Agrega al formulario la fuente obligatoria de la modificación.

    Se usa en modelos sin campo ``fuente`` (RF14: "indicando la fuente de
    cada dato"). No se guarda en el modelo: queda en la auditoría.
    """

    fuente_cambio = forms.ModelChoiceField(
        queryset=FuenteDato.objects.all(),
        label="Fuente de esta carga o modificación",
        help_text=(
            "URL o documento de donde sale la información que estás "
            "cargando. Queda registrada en la auditoría."
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields[CAMPO_FUENTE_CAMBIO]
        # Botón "+" para crear la fuente sin salir del formulario.
        relacion = Auditoria._meta.get_field("fuente").remote_field
        campo.widget = RelatedFieldWidgetWrapper(
            campo.widget, relacion, admin.site,
            can_change_related=False, can_delete_related=False,
        )


class AuditoriaAdminMixin:
    """Registra en ``Auditoria`` todo lo que se guarda desde el admin."""

    def fuente_de_formulario(self, form):
        datos = getattr(form, "cleaned_data", None) or {}
        return datos.get(CAMPO_FUENTE_CAMBIO) or fuente_propia(form.instance)

    def save_model(self, request, obj, form, change):
        anteriores = instantanea_desde_db(obj) if change else {}
        super().save_model(request, obj, form, change)
        registrar_cambios(
            obj, anteriores,
            admin=request.user, fuente=self.fuente_de_formulario(form),
        )

    def save_formset(self, request, form, formset, change):
        fuente_padre = self.fuente_de_formulario(form)
        instancias = formset.save(commit=False)
        for obj in formset.deleted_objects:
            registrar_baja(
                obj, admin=request.user,
                fuente=fuente_propia(obj) or fuente_padre,
            )
            obj.delete()
        for obj in instancias:
            anteriores = instantanea_desde_db(obj)
            obj.save()
            registrar_cambios(
                obj, anteriores, admin=request.user,
                fuente=fuente_propia(obj) or fuente_padre,
            )
        formset.save_m2m()

    def delete_model(self, request, obj):
        registrar_baja(obj, admin=request.user, fuente=fuente_propia(obj))
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            registrar_baja(
                obj, admin=request.user, fuente=fuente_propia(obj)
            )
        super().delete_queryset(request, queryset)
