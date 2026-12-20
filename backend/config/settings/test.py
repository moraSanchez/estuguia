"""Configuración para pytest-django y GitHub Actions."""
from .base import *  # noqa: F401,F403

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
# Las pruebas no consultan DNS; las de validación de correo lo simulan.
CORREO_VERIFICAR_DNS = False
# Las pruebas revisan los correos a institutos en mail.outbox; las del
# envío simulado lo activan.
LEADS_ENVIO_SIMULADO = False
# Sin caché de datos públicos: las pruebas cambian el catálogo y lo leen
# enseguida. Las de la caché la activan.
CATALOGO_CACHE_SEGUNDOS = 0
LISTAS_CACHE_SEGUNDOS = 0
