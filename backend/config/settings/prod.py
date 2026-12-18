"""Configuración de producción (Render). Todo dato sensible viene del
entorno; DEBUG queda siempre apagado."""
from .base import *  # noqa: F401,F403
from .base import MIDDLEWARE, env

DEBUG = False

# WhiteNoise sirve STATIC_ROOT (lo llena collectstatic en build.sh). Va
# justo después de SecurityMiddleware, como pide su documentación.
MIDDLEWARE = list(MIDDLEWARE)
MIDDLEWARE.insert(
    MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,
    "whitenoise.middleware.WhiteNoiseMiddleware",
)

# RNF03: toda comunicación por HTTPS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=3600)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

# El proxy de Render agrega la IP real al final de X-Forwarded-For.
ESTADISTICAS_PROXIES_CONFIABLES = env.int(
    "ESTADISTICAS_PROXIES_CONFIABLES", default=1
)
