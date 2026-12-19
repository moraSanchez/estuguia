"""Formularios del sitio web.

Las reglas de negocio (registro, Google, recuperación de contraseña) se
delegan en ``apps.cuentas.servicios``, igual que la API.
"""
from django import forms
from django.contrib.auth import authenticate, password_validation
from django.forms.models import ModelChoiceIteratorValue

from apps.catalogo import selectors as catalogo_selectors
from apps.catalogo.models import AreaEstudio, Localidad
from apps.comunidad import adjuntos
from apps.comunidad.models import Publicacion, Relacion
from apps.cuentas import servicios
from apps.cuentas.correo import validar_correo_real
from apps.cuentas.models import RangoEtario, Usuario

# Clases del sistema visual (wireframe) para inputs y selects.
INPUT = (
    "w-full px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl "
    "text-sm text-slate-800 outline-none focus:bg-white "
    "focus:border-brand-500 transition"
)
# La contraseña deja lugar a la derecha para el botón de mostrar/ocultar.
INPUT_CONTRASENA = INPUT.replace("px-4", "pl-4 pr-11")
CHECKBOX = (
    "w-4 h-4 text-indigoSoft-600 bg-slate-50 border-slate-300 rounded-md "
    "focus:ring-brand-500 focus:ring-2 accent-indigoSoft-600 transition"
)


def _input(placeholder="", clase=INPUT, **attrs):
    return {"class": clase, "placeholder": placeholder, **attrs}


class LoginForm(forms.Form):
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs=_input("nombre@ejemplo.com", autocomplete="email")
        ),
    )
    password = forms.CharField(
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(
            attrs=_input(
                "••••••••", INPUT_CONTRASENA, autocomplete="current-password"
            )
        ),
    )
    recordar = forms.BooleanField(
        label="Mantener sesión iniciada",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": CHECKBOX}),
    )

    def __init__(self, *args, request=None, **kwargs):
        self.request = request
        self.usuario = None
        # Correo de una cuenta que espera activación (para reenviarla).
        self.cuenta_pendiente_email = ""
        super().__init__(*args, **kwargs)

    def clean(self):
        datos = super().clean()
        if self.errors:
            return datos
        self.usuario = authenticate(
            self.request, username=datos["email"], password=datos["password"]
        )
        if self.usuario is None and servicios.cuenta_pendiente(
            datos["email"], datos["password"]
        ):
            self.cuenta_pendiente_email = datos["email"].lower()
            raise forms.ValidationError(
                "Todavía no activaste tu cuenta. Abrí el enlace que te "
                "mandamos por correo o pedí uno nuevo.",
                code="cuenta_pendiente",
            )
        if self.usuario is None:
            raise forms.ValidationError(
                "El email o la contraseña no son válidos. Por favor, revisá "
                "los datos."
            )
        return datos


class RegistroForm(forms.Form):
    nombre = forms.CharField(
        label="Nombre",
        max_length=70,
        widget=forms.TextInput(
            attrs=_input("Nombre", autocomplete="given-name")
        ),
    )
    apellido = forms.CharField(
        label="Apellido",
        max_length=70,
        widget=forms.TextInput(
            attrs=_input("Apellido", autocomplete="family-name")
        ),
    )
    email = forms.EmailField(
        label="Ingresá tu email",
        widget=forms.EmailInput(
            attrs=_input("nombre@ejemplo.com", autocomplete="email")
        ),
    )
    password = forms.CharField(
        label="Creá una contraseña",
        strip=False,
        widget=forms.PasswordInput(
            attrs=_input(
                "••••••••", INPUT_CONTRASENA, autocomplete="new-password"
            )
        ),
        help_text="Al menos 8 caracteres, no solo números.",
    )
    declara_mayor_18 = forms.BooleanField(
        label="Declaro tener 18 años cumplidos",
        widget=forms.CheckboxInput(attrs={"class": CHECKBOX}),
        error_messages={
            "required": "ESTUGUIA es solo para personas mayores de 18 años."
        },
    )
    acepta_terminos = forms.BooleanField(
        label="Acepto los Términos y Condiciones",
        widget=forms.CheckboxInput(attrs={"class": CHECKBOX}),
        error_messages={
            "required": "Tenés que aceptar los Términos y Condiciones."
        },
    )

    def __init__(self, *args, **kwargs):
        self.cuenta_pendiente_email = ""
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        existente = Usuario.objects.filter(email__iexact=email).first()
        if existente is not None and existente.verificacion_pendiente:
            self.cuenta_pendiente_email = email
            raise forms.ValidationError(
                "Ya empezaste el registro con este correo. Revisá tu "
                "bandeja de entrada o pedí un nuevo enlace de activación."
            )
        if existente is not None:
            raise forms.ValidationError(
                "Este email ya está registrado. Iniciá sesión."
            )
        # Correo real: sintaxis, no descartable y dominio con MX.
        validar_correo_real(email)
        return email

    def clean(self):
        datos = super().clean()
        password = datos.get("password")
        if password and datos.get("email") and datos.get("nombre"):
            candidato = Usuario(
                email=datos["email"], nombre=self.nombre_completo()
            )
            try:
                password_validation.validate_password(password, candidato)
            except forms.ValidationError as error:
                self.add_error("password", error)
        return datos

    def nombre_completo(self):
        return (
            f"{self.cleaned_data['nombre'].strip()} "
            f"{self.cleaned_data['apellido'].strip()}"
        ).strip()

    def save(self):
        # Desde la web, la cuenta queda pendiente hasta activar el correo.
        return servicios.registrar_usuario(
            email=self.cleaned_data["email"],
            nombre=self.nombre_completo(),
            password=self.cleaned_data["password"],
            verificar_correo=True,
        )


class DeclaracionesGoogleForm(forms.Form):
    """Cuenta nueva con Google: faltan las declaraciones (RF01)."""

    declara_mayor_18 = RegistroForm.base_fields["declara_mayor_18"]
    acepta_terminos = RegistroForm.base_fields["acepta_terminos"]


class RecuperarContrasenaForm(forms.Form):
    email = forms.EmailField(
        label="Email de tu cuenta",
        widget=forms.EmailInput(
            attrs=_input("nombre@ejemplo.com", autocomplete="email")
        ),
    )


class PerfilForm(forms.ModelForm):
    """RF03: nombre, nombre visible, zona y áreas de interés.

    La foto se guarda aparte: ver ``views.guardar_foto_perfil``.
    """

    class Meta:
        model = Usuario
        fields = [
            "nombre", "nombre_visible", "localidad", "rango_etario",
            "areas_interes",
        ]
        labels = {
            "nombre": "Nombre y apellido",
            "nombre_visible": "Nombre visible",
            "localidad": "Zona donde vivís o querés estudiar",
            "rango_etario": "Rango de edad (opcional)",
            "areas_interes": "Áreas que te interesan",
        }
        help_texts = {
            "nombre_visible": (
                "Cómo te saludamos en el sitio. Si lo dejás vacío, usamos tu "
                "primer nombre."
            ),
        }
        widgets = {
            "nombre": forms.TextInput(attrs=_input("Nombre y apellido")),
            "nombre_visible": forms.TextInput(
                attrs=_input("Ej.: Luna", autocomplete="nickname")
            ),
            "localidad": forms.Select(attrs={"class": INPUT}),
            "rango_etario": forms.Select(attrs={"class": INPUT}),
            "areas_interes": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["localidad"].queryset = Localidad.objects.all()
        self.fields["localidad"].empty_label = "Seleccioná una zona..."
        self.fields["areas_interes"].queryset = AreaEstudio.objects.all()
        self.fields["areas_interes"].required = False
        self.fields["rango_etario"].choices = [
            ("", "Prefiero no decirlo")
        ] + list(RangoEtario.choices)

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"].strip()
        if not nombre:
            raise forms.ValidationError("El nombre no puede quedar vacío.")
        return nombre

    def clean_nombre_visible(self):
        return " ".join(self.cleaned_data.get("nombre_visible", "").split())


def _campo_contrasena(etiqueta, autocompletar):
    return forms.CharField(
        label=etiqueta,
        strip=False,
        widget=forms.PasswordInput(
            attrs=_input(
                "••••••••", INPUT_CONTRASENA, autocomplete=autocompletar,
                form="form-contrasena",
            )
        ),
    )


class ContrasenaForm(forms.Form):
    """Cambiar la contraseña desde el perfil, o crear la primera.

    Las cuentas que solo ingresan con Google no tienen contraseña: a esas
    no se les pide la actual.
    """

    actual = _campo_contrasena("Contraseña actual", "current-password")
    nueva = _campo_contrasena("Nueva contraseña", "new-password")
    repetida = _campo_contrasena("Repetir nueva contraseña", "new-password")

    def __init__(self, usuario, *args, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)
        if not usuario.has_usable_password():
            del self.fields["actual"]

    def clean_actual(self):
        actual = self.cleaned_data["actual"]
        if not self.usuario.check_password(actual):
            raise forms.ValidationError("La contraseña actual no es correcta.")
        return actual

    def clean_nueva(self):
        nueva = self.cleaned_data["nueva"]
        password_validation.validate_password(nueva, self.usuario)
        return nueva

    def clean_repetida(self):
        repetida = self.cleaned_data["repetida"]
        # Se compara con lo enviado: avisa aunque la nueva sea inválida.
        if repetida != self.data.get(self.add_prefix("nueva")):
            raise forms.ValidationError("Las contraseñas no coinciden.")
        return repetida

    def save(self):
        servicios.restablecer_contrasena(
            self.usuario, self.cleaned_data["nueva"]
        )


class EditarPublicacionForm(forms.Form):
    """Lo que el autor puede cambiar de su publicación.

    Las reglas las aplica ``apps.comunidad.services.editar_publicacion``.
    """

    categoria = forms.ChoiceField(
        label="Categoría",
        required=False,
        choices=[("", "Elegí una categoría")]
        + list(Publicacion.Categoria.choices),
        widget=forms.Select(attrs={"class": INPUT}),
    )
    titulo = forms.CharField(
        label="Título",
        max_length=120,
        widget=forms.TextInput(
            attrs=_input("Ej.: ¿Se puede cursar Enfermería trabajando?")
        ),
    )
    texto = forms.CharField(
        label="Detalle",
        widget=forms.Textarea(attrs=_input(
            "Contá tu duda o tu experiencia...", rows=4,
        )),
    )
    adjunto = forms.FileField(
        label="Adjuntar resumen o imagen",
        required=False,
        widget=forms.FileInput(attrs={
            "class": "sr-only", "data-input-adjunto": "",
            "accept": ".jpg,.jpeg,.png,.webp,.pdf",
        }),
    )
    quitar_adjunto = forms.BooleanField(
        label="Quitar el archivo actual",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": CHECKBOX}),
    )

    def __init__(self, *args, es_resena=False, **kwargs):
        super().__init__(*args, **kwargs)
        if es_resena:
            del self.fields["categoria"]

    def clean_adjunto(self):
        """El archivo ya procesado, o None. Los errores van en el campo."""
        archivo = self.cleaned_data.get("adjunto")
        return adjuntos.procesar(archivo) if archivo else None


class SelectInstituto(forms.Select):
    """Marca los institutos con oferta: los únicos para una consulta."""

    con_oferta = ()

    def create_option(self, name, value, *args, **kwargs):
        opcion = super().create_option(name, value, *args, **kwargs)
        instituto = getattr(value, "instance", None)
        if instituto is not None and instituto in self.con_oferta:
            opcion["attrs"]["data-con-oferta"] = True
        return opcion


class CarreraField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.nombre  # el instituto ya se eligió en el otro campo


class SelectCarrera(forms.Select):
    """Marca cada carrera con su instituto, para filtrarlas en la página."""

    def create_option(self, name, value, *args, **kwargs):
        opcion = super().create_option(name, value, *args, **kwargs)
        carrera = getattr(value, "instance", None)
        if carrera is not None:
            opcion["attrs"]["data-instituto"] = carrera.instituto_id
        return opcion


class PublicacionForm(EditarPublicacionForm):
    """Consulta o reseña de la comunidad (decisión 04).

    Las reglas (moderación, una reseña por instituto) las aplica
    ``apps.comunidad.services.crear_publicacion``.
    """

    quitar_adjunto = None  # solo tiene sentido al editar
    tipo = forms.ChoiceField(
        label="¿Qué querés publicar?",
        choices=Publicacion.Tipo.choices,
        initial=Publicacion.Tipo.CONSULTA,
        widget=forms.RadioSelect,
    )
    instituto = forms.ModelChoiceField(
        label="Instituto",
        required=False,
        queryset=Localidad.objects.none(),
        empty_label="Ninguno / General",
        widget=SelectInstituto(attrs={"class": INPUT}),
    )
    carrera = CarreraField(
        label="Carrera",
        required=False,
        queryset=Localidad.objects.none(),
        empty_label="Ninguna / General",
        widget=SelectCarrera(attrs={"class": f"{INPUT} disabled:opacity-60"}),
    )
    puntaje = forms.TypedChoiceField(
        label="Puntaje",
        required=False,
        coerce=int,
        empty_value=None,
        choices=[("", "—")] + [(n, f"{n} ★") for n in range(5, 0, -1)],
        widget=forms.Select(attrs={"class": INPUT}),
    )
    relacion = forms.ChoiceField(
        label="Tu relación con el tema",
        choices=Relacion.choices,
        widget=forms.Select(attrs={"class": INPUT}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["instituto"].queryset = (
            catalogo_selectors.institutos_para_resenas()
        )
        self.fields["carrera"].queryset = (
            catalogo_selectors.carreras_para_consultas()
        )
        if self.is_bound:
            con_oferta = catalogo_selectors.institutos_con_oferta()
        else:
            # Formulario vacío (cada visita a la comunidad): las opciones
            # salen de la caché. Al enviarlo se leen de la base.
            listas = catalogo_selectors.opciones_comunidad()
            con_oferta = listas["con_oferta"]
            self._mostrar("instituto", listas["institutos"])
            self._mostrar("carrera", listas["carreras"])
        self.fields["instituto"].widget.con_oferta = con_oferta

    def _mostrar(self, nombre, objetos):
        """Opciones ya leídas, con la forma que arma ModelChoiceField."""
        campo = self.fields[nombre]
        campo.choices = [("", campo.empty_label)] + [
            (ModelChoiceIteratorValue(objeto.pk, objeto),
             campo.label_from_instance(objeto))
            for objeto in objetos
        ]

    def clean(self):
        datos = super().clean()
        instituto = datos.get("instituto")
        if (
            instituto is not None
            and datos.get("tipo") == Publicacion.Tipo.CONSULTA
            and instituto not in catalogo_selectors.institutos_con_oferta()
        ):
            self.add_error(
                "instituto", "Elegí un instituto con carreras publicadas."
            )
        return datos
