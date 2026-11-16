"""Formularios del editor de carreras del panel del equipo (/panel/).

Mismas reglas que el Django Admin: una carrera publicada no puede quedar
sin área, título o duración (decisión 03), las sedes de las ofertas tienen
que ser del instituto de la carrera y cada cambio queda auditado (RF15).
"""
from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.utils import timezone

from apps.catalogo.models import (
    AreaEstudio,
    Carrera,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)
from apps.trazabilidad.models import FuenteDato

from .forms import INPUT, _input

SELECT = INPUT + " pr-8"
TEXTAREA = INPUT + " min-h-[6rem]"
FECHA = INPUT


class CarreraPanelForm(forms.ModelForm):
    """Datos de la carrera y, opcionalmente, una fuente nueva."""

    nueva_fuente_tipo = forms.ChoiceField(
        label="Tipo de fuente",
        required=False,
        choices=[("", "Elegí el tipo")] + list(FuenteDato.Tipo.choices),
        widget=forms.Select(attrs={"class": SELECT}),
    )
    nueva_fuente_url = forms.CharField(
        label="URL o documento",
        required=False,
        max_length=500,
        widget=forms.TextInput(
            attrs=_input("https://… o nombre del documento")
        ),
    )
    nueva_fuente_fecha = forms.DateField(
        label="Fecha de obtención",
        required=False,
        widget=forms.DateInput(
            attrs={"class": FECHA, "type": "date"}, format="%Y-%m-%d"
        ),
    )

    class Meta:
        model = Carrera
        fields = [
            "nombre", "titulo", "area", "duracion_anios", "requisitos",
            "fuente",
        ]
        labels = {
            "nombre": "Nombre de la carrera",
            "titulo": "Título que otorga",
            "area": "Área de estudio",
            "duracion_anios": "Duración (años)",
            "requisitos": "Requisitos de ingreso",
            "fuente": "Fuente del dato",
        }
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

    def __init__(self, *args, quiere_publicar=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.quiere_publicar = quiere_publicar
        self.fields["area"].queryset = AreaEstudio.objects.order_by("nombre")
        self.fields["area"].empty_label = "Sin área (no se puede publicar)"
        self.fields["fuente"].queryset = FuenteDato.objects.order_by(
            "-fecha_obtencion", "url_o_documento"
        )
        self.fields["fuente"].required = False
        self.fields["fuente"].help_text = (
            "O cargá una fuente nueva abajo: reemplaza a esta."
        )
        self.fields["nueva_fuente_fecha"].initial = timezone.localdate()

    def clean(self):
        datos = super().clean()
        tipo = datos.get("nueva_fuente_tipo")
        url = (datos.get("nueva_fuente_url") or "").strip()
        if tipo or url:
            if not tipo:
                self.add_error(
                    "nueva_fuente_tipo", "Elegí el tipo de fuente."
                )
            if not url:
                self.add_error(
                    "nueva_fuente_url", "Indicá la URL o el documento."
                )
            if not datos.get("nueva_fuente_fecha"):
                self.add_error("nueva_fuente_fecha", "Indicá la fecha.")
        elif not datos.get("fuente"):
            self.add_error("fuente", "Elegí una fuente o cargá una nueva.")

        # Decisión 03: publicada (o a publicar) = área, título y duración.
        publicada = self.instance.estado == Carrera.Estado.PUBLICADA
        if self.quiere_publicar or publicada:
            faltan = {
                "area": "Elegí el área para publicarla.",
                "titulo": "Indicá el título para publicarla.",
                "duracion_anios": "Indicá la duración para publicarla.",
            }
            for campo, mensaje in faltan.items():
                if datos.get(campo) in (None, "") and campo not in self.errors:
                    self.add_error(campo, mensaje)
        return datos

    def nueva_fuente(self):
        """FuenteDato (sin guardar) cargada en el formulario, o None."""
        datos = self.cleaned_data
        if not datos.get("nueva_fuente_tipo"):
            return None
        return FuenteDato(
            tipo=datos["nueva_fuente_tipo"],
            url_o_documento=datos["nueva_fuente_url"].strip(),
            fecha_obtencion=datos["nueva_fuente_fecha"],
        )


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
