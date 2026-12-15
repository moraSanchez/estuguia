"""Formularios del editor de carreras del panel del equipo (/panel/).

Mismas reglas que el Django Admin: una carrera publicada no puede quedar
sin área, título o duración (decisión 03), las sedes de las ofertas tienen
que ser del instituto de la carrera y cada cambio queda auditado (RF15).
"""
from django import forms
from django.forms import inlineformset_factory

from apps.catalogo.forms import (
    CAMPOS_OFERTA,
    CarreraEditorForm,
    FilasFormSet,
    OfertaFormSet,
    PeriodoEditorForm,
)
from apps.catalogo.models import Carrera, OfertaSede, PeriodoInscripcion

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


OfertasFormSet = inlineformset_factory(
    Carrera,
    OfertaSede,
    formset=OfertaFormSet,
    fields=CAMPOS_OFERTA,
    extra=1,
    can_delete=True,
    widgets={
        "sede": forms.Select(attrs={"class": SELECT}),
        "modalidad": forms.Select(attrs={"class": SELECT}),
        "turnos": forms.TextInput(attrs=_input("Ej.: Mañana, Noche")),
    },
)


class PeriodoPanelForm(PeriodoEditorForm):
    """``PeriodoEditorForm`` con el estilo de la web."""

    class Meta(PeriodoEditorForm.Meta):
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


PeriodosFormSet = inlineformset_factory(
    Carrera,
    PeriodoInscripcion,
    form=PeriodoPanelForm,
    formset=FilasFormSet,
    extra=1,
    can_delete=True,
)
