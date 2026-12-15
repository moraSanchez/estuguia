"""Formularios del editor de carreras del panel del equipo (/panel/).

Mismas reglas que el Django Admin: una carrera publicada no puede quedar
sin área, título o duración (decisión 03), las sedes de las ofertas tienen
que ser del instituto de la carrera y cada cambio queda auditado (RF15).
"""
from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory

from apps.catalogo.forms import CarreraEditorForm
from apps.catalogo.models import (
    Carrera,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)

from .forms import INPUT, _input

SELECT = INPUT + " pr-8"
TEXTAREA = INPUT + " min-h-[6rem]"
FECHA = INPUT


class CarreraPanelForm(CarreraEditorForm):
    """``CarreraEditorForm`` con el estilo de la web."""

    class Meta(CarreraEditorForm.Meta):
        widgets = {
            "nombre": forms.TextInput(attrs=_input()),
            "titulo": forms.TextInput(
                attrs=_input("Ej.: Técnico/a Superior en Análisis de Sistemas")
            ),
            "area": forms.Select(attrs={"class": SELECT}),
            "duracion_anios": forms.NumberInput(
                attrs=_input("Ej.: 3", step="0.5", min="0", max="9")
            ),
            "requisitos": forms.Textarea(
                attrs={"class": TEXTAREA, "rows": 3,
                       "placeholder": "Ej.: secundario completo."}
            ),
            "fuente": forms.Select(attrs={"class": SELECT}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo, attrs in {
            "nueva_fuente_tipo": {"class": SELECT},
            "nueva_fuente_url": _input("https://… o nombre del documento"),
            "nueva_fuente_fecha": {"class": FECHA},
        }.items():
            self.fields[campo].widget.attrs.update(attrs)


class OfertaFormSet(BaseInlineFormSet):
    """Ofertas por sede: solo sedes del instituto de la carrera."""

    def add_fields(self, form, index):
        # Corre para cada fila y para la fila vacía (empty_form).
        super().add_fields(form, index)
        form.fields["sede"].queryset = Sede.objects.filter(
            instituto_id=self.instance.instituto_id
        ).select_related("localidad").order_by("direccion")
        form.fields["sede"].label_from_instance = (
            lambda sede: f"{sede.direccion} ({sede.localidad})"
        )


OfertasFormSet = inlineformset_factory(
    Carrera,
    OfertaSede,
    formset=OfertaFormSet,
    fields=["sede", "modalidad", "turnos"],
    extra=1,
    can_delete=True,
    widgets={
        "sede": forms.Select(attrs={"class": SELECT}),
        "modalidad": forms.Select(attrs={"class": SELECT}),
        "turnos": forms.TextInput(attrs=_input("Ej.: Mañana, Noche")),
    },
)


class PeriodoForm(forms.ModelForm):
    class Meta:
        model = PeriodoInscripcion
        fields = ["ciclo_lectivo", "fecha_inicio", "fecha_fin"]
        widgets = {
            "ciclo_lectivo": forms.NumberInput(
                attrs=_input("Ej.: 2027", min="2020", max="2100")
            ),
            "fecha_inicio": forms.DateInput(
                attrs={"class": FECHA, "type": "date"}, format="%Y-%m-%d"
            ),
            "fecha_fin": forms.DateInput(
                attrs={"class": FECHA, "type": "date"}, format="%Y-%m-%d"
            ),
        }

    def clean(self):
        datos = super().clean()
        inicio, fin = datos.get("fecha_inicio"), datos.get("fecha_fin")
        if inicio and fin and fin < inicio:
            self.add_error(
                "fecha_fin", "Tiene que ser igual o posterior al inicio."
            )
        return datos


PeriodosFormSet = inlineformset_factory(
    Carrera,
    PeriodoInscripcion,
    form=PeriodoForm,
    extra=1,
    can_delete=True,
)
