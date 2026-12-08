"""Usuario de ESTUGUIA (estudiantes y administradoras).

DER (Sección 14): USUARIO.
Ajustes: ver docs/decisiones/01-extensiones-der.md (A, B, C1) y
docs/decisiones/02-aceptacion-terminos.md (C7).
"""
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models
from django.utils import timezone


class UsuarioManager(BaseUserManager):
    """Manager con el correo como identificador de inicio de sesión."""

    use_in_migrations = True

    def get_by_natural_key(self, email):
        # Los correos se guardan en minúsculas; el login no distingue
        # mayúsculas (ej. "Luna@Mail.com" entra como "luna@mail.com").
        return self.get(email__iexact=email)

    def _crear(self, email, password, **campos):
        if not email:
            raise ValueError("El correo electrónico es obligatorio.")
        email = self.normalize_email(email).lower()
        usuario = self.model(email=email, **campos)
        if password:
            usuario.set_password(password)
        else:
            # Cuentas creadas con Google no tienen contraseña local.
            usuario.set_unusable_password()
        usuario.save(using=self._db)
        return usuario

    def create_user(self, email, password=None, **campos):
        campos.setdefault("is_staff", False)
        campos.setdefault("is_superuser", False)
        return self._crear(email, password, **campos)

    def create_superuser(self, email, password=None, **campos):
        campos.setdefault("rol", Usuario.Rol.ADMINISTRADORA)
        campos.setdefault("declara_mayor_18", True)
        campos.setdefault("acepta_terminos_en", timezone.now())
        campos["is_staff"] = True
        campos["is_superuser"] = True
        return self._crear(email, password, **campos)


class RangoEtario(models.TextChoices):
    DE_18_A_20 = "18-20", "18 a 20 años"
    DE_21_A_24 = "21-24", "21 a 24 años"
    DE_25_A_29 = "25-29", "25 a 29 años"
    DE_30_A_39 = "30-39", "30 a 39 años"
    DE_40_O_MAS = "40+", "40 años o más"


class Usuario(AbstractBaseUser, PermissionsMixin):
    """Estudiante o administradora. El rol define los permisos (RNF03)."""

    class Rol(models.TextChoices):
        ESTUDIANTE = "estudiante", "Estudiante"
        ADMINISTRADORA = "administradora", "Administradora"
        # Reservado para la Fase 2 (panel institucional de solo lectura).
        LECTOR_INSTITUCIONAL = "lector_institucional", "Lector institucional"

    # Decisión A: reemplaza a firebase_uid del DER.
    google_sub = models.CharField(
        "identificador de Google",
        max_length=255,
        unique=True,
        null=True,
        blank=True,
        help_text="Claim 'sub' del ID token de Google Sign-In.",
    )
    nombre = models.CharField(max_length=150)
    # Cómo se la saluda en el sitio (barra de navegación y perfil). Si está
    # vacío se usa el primer nombre. No reemplaza al alias de la comunidad.
    # db_default: el código de otras ramas (sin estos campos) puede seguir
    # creando usuarios en la base compartida.
    nombre_visible = models.CharField(
        "nombre visible", max_length=40, blank=True, db_default=""
    )
    # Cambia cada vez que se sube o quita la foto: evita que el navegador
    # muestre la anterior y permite saber si hay foto sin otra consulta.
    # 0 = sin foto. La imagen está en AvatarUsuario.
    avatar_version = models.PositiveIntegerField(
        default=0, db_default=0, editable=False
    )
    email = models.EmailField("correo electrónico", unique=True)
    rol = models.CharField(
        max_length=25, choices=Rol.choices, default=Rol.ESTUDIANTE
    )
    declara_mayor_18 = models.BooleanField(
        "declara ser mayor de 18 años", default=False
    )
    # Extensión C7 (RF01, Sección 6.5): fecha en que aceptó los Términos
    # y Condiciones. NULL = no los aceptó (ej. cuentas creadas a mano).
    acepta_terminos_en = models.DateTimeField(
        "aceptó los Términos y Condiciones el",
        null=True,
        blank=True,
    )
    localidad = models.ForeignKey(
        "catalogo.Localidad",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="usuarios",
        help_text="Zona del usuario, usada para recomendaciones y cercanía.",
    )
    # Decisión 05: rango etario opcional para el perfil agregado del panel
    # institucional (RF25). Minimización de datos: no se pide la fecha de
    # nacimiento y nunca se muestra por usuario.
    rango_etario = models.CharField(
        "rango de edad",
        max_length=10,
        choices=RangoEtario.choices,
        blank=True,
        db_default="",
    )
    fecha_alta = models.DateTimeField(default=timezone.now)
    # Extensión C1 (RF03): áreas de interés del perfil.
    areas_interes = models.ManyToManyField(
        "catalogo.AreaEstudio",
        through="UsuarioAreaInteres",
        blank=True,
        related_name="usuarios_interesados",
        verbose_name="áreas de interés",
    )

    # Registro con correo y contraseña desde la web: la cuenta queda
    # inactiva hasta abrir el enlace de activación. Distingue estas
    # cuentas de las desactivadas por el equipo (que no se reactivan solas).
    # db_default: las cuentas existentes y las de otras ramas no cambian.
    verificacion_pendiente = models.BooleanField(
        "correo pendiente de verificación", default=False, db_default=False
    )

    # Campos técnicos que requiere Django para sesión y panel de admin.
    is_active = models.BooleanField("activo", default=True)
    is_staff = models.BooleanField("acceso al panel", default=False)

    objects = UsuarioManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["nombre"]

    class Meta:
        db_table = "usuario"
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        ordering = ["-fecha_alta"]

    def __str__(self):
        return f"{self.nombre} <{self.email}>"

    @property
    def es_administradora(self):
        return self.rol == self.Rol.ADMINISTRADORA

    @property
    def acepto_terminos(self):
        return self.acepta_terminos_en is not None

    @property
    def nombre_para_mostrar(self):
        """Nombre visible o, si no hay, el primer nombre."""
        if self.nombre_visible:
            return self.nombre_visible
        partes = (self.nombre or "").split()
        return partes[0] if partes else self.email.split("@")[0]

    @property
    def iniciales(self):
        partes = (self.nombre_visible or self.nombre or self.email).split()
        return "".join(p[0] for p in partes[:2]).upper()

    @property
    def tiene_avatar(self):
        return self.avatar_version > 0


class AvatarUsuario(models.Model):
    """Foto de perfil, ya recortada y comprimida (ver cuentas.avatar).

    Está en su propia tabla para que la imagen no se lea en cada request
    junto con el usuario de la sesión.
    """

    usuario = models.OneToOneField(
        Usuario,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="avatar",
    )
    imagen = models.BinaryField()
    tipo_contenido = models.CharField(max_length=30, default="image/webp")
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "avatar_usuario"
        verbose_name = "foto de perfil"
        verbose_name_plural = "fotos de perfil"

    def __str__(self):
        return f"Foto de {self.usuario}"


class UsuarioAreaInteres(models.Model):
    """Extensión C1: relación N:M entre Usuario y AreaEstudio."""

    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE)
    area = models.ForeignKey("catalogo.AreaEstudio", on_delete=models.CASCADE)

    class Meta:
        db_table = "usuario_area_interes"
        verbose_name = "área de interés del usuario"
        verbose_name_plural = "áreas de interés de usuarios"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "area"],
                name="usuario_area_interes_unica",
            ),
        ]

    def __str__(self):
        return f"{self.usuario} — {self.area}"
