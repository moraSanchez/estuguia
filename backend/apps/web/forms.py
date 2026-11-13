"""Formularios del sitio web.

Las reglas de negocio (registro, Google, recuperación de contraseña) se
delegan en ``apps.cuentas.servicios``, igual que la API.
"""
from django import forms
from django.contrib.auth import authenticate, password_validation

from apps.catalogo.models import AreaEstudio, Localidad
from apps.cuentas import servicios
from apps.cuentas.models import Usuario

# Clases del maquetado para inputs y selects.
INPUT = (
    "w-full px-4 py-2.5 bg-gray-50 border border-gray-300 rounded-xl "
    "text-sm font-medium outline-none focus:bg-white focus:border-blue-600 "
    "transition"
)
# La contraseña deja lugar a la derecha para el botón de mostrar/ocultar.
INPUT_CONTRASENA = INPUT.replace("px-4", "pl-4 pr-11")
CHECKBOX = (
    "w-4 h-4 text-blue-600 bg-gray-50 border-gray-300 rounded-md "
    "focus:ring-blue-500 focus:ring-2 accent-blue-600 transition"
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
        super().__init__(*args, **kwargs)

    def clean(self):
        datos = super().clean()
        if self.errors:
            return datos
        self.usuario = authenticate(
            self.request, username=datos["email"], password=datos["password"]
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

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Este email ya está registrado. Iniciá sesión."
            )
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
        return servicios.registrar_usuario(
            email=self.cleaned_data["email"],
            nombre=self.nombre_completo(),
            password=self.cleaned_data["password"],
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
    """RF03: nombre, zona y áreas de interés."""

    class Meta:
        model = Usuario
        fields = ["nombre", "localidad", "areas_interes"]
        labels = {
            "nombre": "Tu nombre",
            "localidad": "Zona donde vivís o querés estudiar",
            "areas_interes": "Áreas que te interesan",
        }
        widgets = {
            "nombre": forms.TextInput(attrs=_input("Nombre y apellido")),
            "localidad": forms.Select(attrs={"class": INPUT}),
            "areas_interes": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["localidad"].queryset = Localidad.objects.all()
        self.fields["localidad"].empty_label = "Seleccioná una zona..."
        self.fields["areas_interes"].queryset = AreaEstudio.objects.all()
        self.fields["areas_interes"].required = False

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"].strip()
        if not nombre:
            raise forms.ValidationError("El nombre no puede quedar vacío.")
        return nombre
