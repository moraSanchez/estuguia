"""Configuración para pytest-django y GitHub Actions."""
from .base import *  # noqa: F401,F403

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
# Las pruebas no consultan DNS; las de validación de correo lo simulan.
CORREO_VERIFICAR_DNS = False
