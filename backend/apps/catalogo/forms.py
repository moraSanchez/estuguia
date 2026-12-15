"""Reglas del editor de carreras del equipo.

Las comparten la web (``/panel/``, que les agrega los estilos) y la API
de la app, así validan igual y con los mismos mensajes. Son las del
Django Admin: una carrera publicada no puede quedar sin área, título o
duración (decisión 03).
"""
from django import forms
from django.utils import timezone

from apps.trazabilidad.models import FuenteDato

from .models import AreaEstudio, Carrera

SIN_AREA = "Sin área (no se puede publicar)"


class CarreraEditorForm(forms.ModelForm):
    """Datos de la carrera y, opcionalmente, una fuente nueva."""

    nueva_fuente_tipo = forms.ChoiceField(
        label="Tipo de fuente",
        required=False,
        choices=[("", "Elegí el tipo")] + list(FuenteDato.Tipo.choices),
    )
    nueva_fuente_url = forms.CharField(
        label="URL o documento", required=False, max_length=500,
    )
    nueva_fuente_fecha = forms.DateField(
        label="Fecha de obtención",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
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

    def __init__(self, *args, quiere_publicar=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.quiere_publicar = quiere_publicar
        self.fields["area"].queryset = AreaEstudio.objects.order_by("nombre")
        self.fields["area"].empty_label = SIN_AREA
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
