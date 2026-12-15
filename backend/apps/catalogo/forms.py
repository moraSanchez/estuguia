"""Reglas de los editores del equipo: carreras, institutos y convenios.

Las de carreras las comparten la web (``/panel/``, que les agrega los
estilos) y la API de la app, así validan igual y con los mismos mensajes.
Son las del Django Admin: una carrera publicada no puede quedar sin área,
título o duración (decisión 03) y las sedes de las ofertas tienen que ser
del instituto de la carrera. Las de institutos y convenios las comparten
el Django Admin y la app.
"""
from django import forms
from django.core.exceptions import NON_FIELD_ERRORS
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.forms.formsets import DELETION_FIELD_NAME
from django.utils import timezone

from apps.trazabilidad.models import FuenteDato

from .models import (
    AreaEstudio,
    Carrera,
    Convenio,
    Instituto,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)
from .selectors import etiqueta_sede, sedes_de_instituto

SIN_AREA = "Sin área (no se puede publicar)"
FILA_INEXISTENTE = "Ya no existe: alguien la quitó. Volvé a abrir la carrera."
SEDE_REPETIDA = "Esa sede ya está cargada en otra fila."


class FuenteEditorMixin(forms.Form):
    """Elegir una fuente ya cargada (``fuente``) o cargar una nueva."""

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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fuente"].queryset = FuenteDato.objects.order_by(
            "-fecha_obtencion", "url_o_documento"
        )
        self.fields["fuente"].required = False
        self.fields["nueva_fuente_fecha"].initial = timezone.localdate()

    def validar_fuente(self, datos):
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


class CarreraEditorForm(FuenteEditorMixin, forms.ModelForm):
    """Datos de la carrera y, opcionalmente, una fuente nueva."""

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
        self.fields["fuente"].help_text = (
            "O cargá una fuente nueva abajo: reemplaza a esta."
        )

    def clean(self):
        datos = super().clean()
        self.validar_fuente(datos)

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


class CarreraNuevaForm(FuenteEditorMixin, forms.ModelForm):
    """Lo mínimo para cargar una carrera: queda en borrador."""

    quiere_publicar = False

    class Meta:
        model = Carrera
        fields = ["instituto", "nombre", "fuente"]

    def clean(self):
        datos = super().clean()
        self.validar_fuente(datos)
        return datos


# ---------------------------------------------------------------------
# Sedes e inscripción
# ---------------------------------------------------------------------
class FilasFormSet(BaseInlineFormSet):
    fila_inexistente = FILA_INEXISTENTE

    def add_fields(self, form, index):
        # Corre para cada fila y para la fila vacía (empty_form).
        super().add_fields(form, index)
        form.fields[self._pk_field.name].error_messages["invalid_choice"] = (
            self.fila_inexistente
        )


class OfertaFormSet(FilasFormSet):
    """Ofertas por sede: solo sedes del instituto de la carrera."""

    def add_fields(self, form, index):
        super().add_fields(form, index)
        form.fields["sede"].queryset = sedes_de_instituto(
            self.instance.instituto_id
        )
        form.fields["sede"].label_from_instance = etiqueta_sede

    def clean(self):
        # Una oferta por sede. También cuenta lo guardado: puede haber
        # filas que no se mandaron, y dos filas no pueden intercambiar sus
        # sedes porque se guardan de a una.
        conservadas = [
            form for form in self.forms
            if not form.cleaned_data.get(DELETION_FIELD_NAME)
        ]
        quitadas = {
            form.instance.pk for form in self.forms
            if form not in conservadas
        }
        guardadas = {
            sede: pk
            for pk, sede in self.instance.ofertas.order_by().values_list(
                "pk", "sede_id"
            )
            if pk not in quitadas
        }
        vistas = set()
        for form in conservadas:
            sede = form.cleaned_data.get("sede")
            if sede is None:
                continue
            duenia = guardadas.get(sede.pk, form.instance.pk)
            if sede.pk in vistas or duenia != form.instance.pk:
                form.add_error("sede", SEDE_REPETIDA)
            vistas.add(sede.pk)
        super().clean()


class PeriodoEditorForm(forms.ModelForm):
    class Meta:
        model = PeriodoInscripcion
        fields = ["ciclo_lectivo", "fecha_inicio", "fecha_fin"]

    def clean(self):
        datos = super().clean()
        inicio, fin = datos.get("fecha_inicio"), datos.get("fecha_fin")
        if inicio and fin and fin < inicio:
            self.add_error(
                "fecha_fin", "Tiene que ser igual o posterior al inicio."
            )
        return datos


CAMPOS_OFERTA = ["sede", "modalidad", "turnos"]

_OfertasFilas = inlineformset_factory(
    Carrera, OfertaSede, formset=OfertaFormSet, fields=CAMPOS_OFERTA,
    extra=0,
)
_PeriodosFilas = inlineformset_factory(
    Carrera, PeriodoInscripcion, form=PeriodoEditorForm,
    formset=FilasFormSet, extra=0,
)


def ofertas_desde_filas(carrera, filas):
    """Formset de ofertas con las filas que manda la app.

    Cada fila es un dict con los campos del formulario, ``id`` si ya
    existe y ``quitar`` para borrarla. Las que no se mandan no se tocan.
    """
    return _formset_desde_filas(_OfertasFilas, "ofertas", carrera, filas)


def periodos_desde_filas(carrera, filas):
    """Igual que ``ofertas_desde_filas``, con los períodos."""
    return _formset_desde_filas(_PeriodosFilas, "periodos", carrera, filas)


def _formset_desde_filas(clase, prefijo, carrera, filas):
    # Un formset espera primero las filas que ya existen.
    orden = sorted(
        range(len(filas)), key=lambda i: filas[i].get("id") is None
    )
    datos = {
        f"{prefijo}-TOTAL_FORMS": len(filas),
        f"{prefijo}-INITIAL_FORMS": sum(
            fila.get("id") is not None for fila in filas
        ),
    }
    for posicion, indice in enumerate(orden):
        for campo, valor in filas[indice].items():
            if campo == "quitar":
                campo = DELETION_FIELD_NAME
            datos[f"{prefijo}-{posicion}-{campo}"] = (
                "" if valor is None else valor
            )
    formset = clase(datos, instance=carrera, prefix=prefijo)
    formset.orden_filas = orden
    return formset


def errores_de_filas(formset):
    """Errores generales y de cada fila, en el orden en que se mandaron."""
    filas = [{} for _ in formset.orden_filas]
    for form, indice in zip(formset.forms, formset.orden_filas):
        # Los datos de una fila que se quita no importan.
        if not form.cleaned_data.get(DELETION_FIELD_NAME):
            filas[indice] = errores_por_campo(form)
    return {
        "non_field_errors": list(formset.non_form_errors()), "filas": filas,
    }


def errores_por_campo(form):
    return {
        "non_field_errors" if campo == NON_FIELD_ERRORS else campo:
            list(errores)
        for campo, errores in form.errors.items()
    }


# ---------------------------------------------------------------------
# Institutos y convenios
# ---------------------------------------------------------------------
class ReglasInstitutoMixin:
    """Validaciones de un instituto, en el admin y en la app."""

    def clean_cue(self):
        cue = self.cleaned_data.get("cue") or ""
        repetido = cue and Instituto.objects.filter(cue=cue).exclude(
            pk=self.instance.pk
        ).exists()
        if repetido:
            raise forms.ValidationError("Ya hay otro instituto con ese CUE.")
        return cue

    def clean_redes_sociales(self):
        # Si se vacía el campo, el formulario devuelve None y la columna
        # no admite nulos: se guarda como objeto vacío.
        return self.cleaned_data.get("redes_sociales") or {}


class InstitutoEditorForm(
    ReglasInstitutoMixin, FuenteEditorMixin, forms.ModelForm
):
    """Editor de institutos de la app. La fuente queda en la auditoría."""

    fuente = forms.ModelChoiceField(FuenteDato.objects.none())

    class Meta:
        model = Instituto
        fields = [
            "nombre", "cue", "gestion", "sitio_web", "email_contacto",
            "telefono", "redes_sociales", "convenio_activo", "verificado_en",
        ]

    def clean(self):
        datos = super().clean()
        self.validar_fuente(datos)
        return datos


class SedeFormSet(FilasFormSet):
    fila_inexistente = (
        "Ya no existe: alguien la quitó. Volvé a abrir el instituto."
    )


_SedesFilas = inlineformset_factory(
    Instituto, Sede, formset=SedeFormSet, extra=0,
    fields=["direccion", "localidad", "lat", "lng", "cueanexo"],
)


def sedes_desde_filas(instituto, filas):
    """Igual que ``ofertas_desde_filas``, con las sedes del instituto."""
    return _formset_desde_filas(_SedesFilas, "sedes", instituto, filas)


class ConvenioEditorForm(forms.ModelForm):
    """Los campos que se editan de un convenio en el Django Admin."""

    class Meta:
        model = Convenio
        fields = [
            "instituto", "tipo", "email_contacto", "fecha_inicio", "estado",
            "plan", "estado_suscripcion", "suscripcion_inicio",
            "suscripcion_vence", "cancelar_al_vencer",
        ]
