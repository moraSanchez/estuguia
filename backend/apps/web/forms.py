"""Formularios del sitio web.

Las reglas de negocio (registro, Google, recuperación de contraseña) se
delegan en ``apps.cuentas.servicios``, igual que la API.
"""
from django import forms
from django.contrib.auth import authenticate, password_validation

from apps.catalogo import selectors as catalogo_selectors
from apps.catalogo.models import AreaEstudio, Localidad
from apps.comunidad.models import Publicacion, Relacion
from apps.cuentas import avatar, servicios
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
    """RF03: nombre, nombre visible, foto, zona y áreas de interés."""

    foto = forms.FileField(
        label="Foto de perfil",
        required=False,
        help_text="JPG, PNG, WebP o GIF, hasta 5 MB. Se recorta cuadrada.",
        widget=forms.FileInput(
            attrs={
                "accept": "image/jpeg,image/png,image/webp,image/gif",
                "class": "sr-only",
                "data-input-foto": "",
            }
        ),
    )
    quitar_foto = forms.BooleanField(
        label="Quitar la foto actual",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": CHECKBOX}),
    )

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
        self.foto_procesada = None

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"].strip()
        if not nombre:
            raise forms.ValidationError("El nombre no puede quedar vacío.")
        return nombre

    def clean_nombre_visible(self):
        return " ".join(self.cleaned_data.get("nombre_visible", "").split())

    def clean_foto(self):
        foto = self.cleaned_data.get("foto")
        if foto:
            # Se procesa acá para mostrar el error junto al campo.
            self.foto_procesada = avatar.procesar_imagen(foto)
        return foto

    def save(self, commit=True):
        usuario = super().save(commit=commit)
        if commit:
            if self.foto_procesada:
                avatar.guardar_bytes(usuario, self.foto_procesada)
            elif self.cleaned_data.get("quitar_foto"):
                avatar.quitar_avatar(usuario)
        return usuario


class PublicacionForm(forms.Form):
    """Consulta o reseña de la comunidad (decisión 04).

    Las reglas (moderación, una reseña por instituto) las aplica
    ``apps.comunidad.services.crear_publicacion``.
    """

    tipo = forms.ChoiceField(
        label="¿Qué querés publicar?",
        choices=Publicacion.Tipo.choices,
        initial=Publicacion.Tipo.CONSULTA,
        widget=forms.RadioSelect,
    )
    categoria = forms.ChoiceField(
        label="Categoría",
        required=False,
        choices=[("", "Elegí una categoría")]
        + list(Publicacion.Categoria.choices),
        widget=forms.Select(attrs={"class": INPUT}),
    )
    instituto = forms.ModelChoiceField(
        label="Instituto",
        required=False,
        queryset=Localidad.objects.none(),
        empty_label="Elegí el instituto",
        widget=forms.Select(attrs={"class": INPUT}),
    )
    puntaje = forms.TypedChoiceField(
        label="Puntaje",
        required=False,
        coerce=int,
        empty_value=None,
        choices=[("", "—")] + [(n, f"{n} ★") for n in range(5, 0, -1)],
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
        min_length=20,
        widget=forms.Textarea(attrs=_input(
            "Contá tu duda o tu experiencia (mínimo 20 caracteres).",
            rows=4,
        )),
    )
    relacion = forms.ChoiceField(
        label="Tu relación con el tema",
        choices=Relacion.choices,
        widget=forms.Select(attrs={"class": INPUT}),
    )
    normas = forms.BooleanField(
        label=(
            "Acepto las normas de la comunidad: sin datos personales de "
            "terceros, insultos ni publicidad."
        ),
        widget=forms.CheckboxInput(attrs={"class": CHECKBOX}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["instituto"].queryset = (
            catalogo_selectors.institutos_para_resenas()
        )

    def clean(self):
        datos = super().clean()
        datos.pop("normas", None)
        return datos
