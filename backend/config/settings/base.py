"""Configuración común a todos los entornos de ESTUGUIA.

Los valores sensibles se leen de variables de entorno (archivo
``backend/.env`` en desarrollo; ver ``backend/.env.example``).
"""
from datetime import timedelta
from pathlib import Path

import environ

# backend/
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

# ---------------------------------------------------------------------
# Aplicaciones
# ---------------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    # Lista negra de refresh tokens: permite cerrar sesión en la API.
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
]

LOCAL_APPS = [
    # Dominio (agus)
    "apps.catalogo",
    "apps.trazabilidad",
    "apps.monitoreo",
    "apps.vocacional",
    "apps.interacciones",
    "apps.estadisticas",
    "apps.comunidad",
    "apps.suscripciones",
    # Usuarios, API y web (mora)
    "apps.cuentas",
    "apps.api",
    "apps.web",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.web.context_processors.sitio",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------------
# Base de datos: PostgreSQL + pgvector
#
# Dos formas de configurarla (gana DATABASE_URL si está definida):
#   1. DATABASE_URL=postgres://usuario:clave@host:5432/base  (CI, Render)
#   2. DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT   (Supabase, local)
#
# SSL: DB_SSLMODE (disable, prefer, require, verify-full...). Si no se
# define, se usa "require" para servidores externos (ej. Supabase) y no
# se fuerza nada para localhost.
#
# Pooler en modo transacción (Supabase Shared Transaction Pooler, puerto
# 6543): DB_TRANSACTION_POOLER=True. Si no se define, se activa solo
# cuando el puerto es 6543.
# ---------------------------------------------------------------------
HOSTS_LOCALES = {"", "localhost", "127.0.0.1", "::1"}

if env("DATABASE_URL", default=""):
    DATABASES = {"default": env.db("DATABASE_URL")}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME"),
            "USER": env("DB_USER"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", default="localhost"),
            "PORT": env("DB_PORT", default="5432"),
        }
    }

_db_host = DATABASES["default"].get("HOST", "")
_db_sslmode = env(
    "DB_SSLMODE",
    default="" if _db_host in HOSTS_LOCALES else "require",
)
if _db_sslmode:
    DATABASES["default"].setdefault("OPTIONS", {})["sslmode"] = _db_sslmode

# En modo transacción el pooler puede asignar otra conexión del servidor
# en cada transacción, así que no sirven los prepared statements ni los
# cursores del lado del servidor:
# - prepare_threshold=None: psycopg 3 nunca prepara sentencias.
# - DISABLE_SERVER_SIDE_CURSORS: QuerySet.iterator() usa cursores
#   del cliente.
DB_TRANSACTION_POOLER = env.bool(
    "DB_TRANSACTION_POOLER",
    default=str(DATABASES["default"].get("PORT", "")) == "6543",
)
if DB_TRANSACTION_POOLER:
    DATABASES["default"].setdefault("OPTIONS", {})["prepare_threshold"] = None
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True

DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
# Verifica la conexión antes de reutilizarla: el pooler o el servidor
# pueden cerrar conexiones inactivas.
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

# El DER usa "int PK": claves autoincrementales de 32 bits.
# EventoUso declara su propio BigAutoField (bigint PK en el DER).
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

# ---------------------------------------------------------------------
# Autenticación
# ---------------------------------------------------------------------
AUTH_USER_MODEL = "cuentas.Usuario"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation."
             "UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation."
             "MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation."
             "CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation."
             "NumericPasswordValidator"},
]

# ---------------------------------------------------------------------
# Django REST Framework + JWT (consumido por la app Android)
# ---------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "apps.api.paginacion.PaginacionEstandar",
    # RNF03: limita los intentos en los endpoints de autenticación
    # (registro, login, Google y recuperación de contraseña).
    "DEFAULT_THROTTLE_RATES": {
        "autenticacion": env("API_LIMITE_AUTENTICACION", default="10/min"),
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    # Cada refresh entrega un refresh token nuevo y anula el anterior.
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

# URL pública del sitio web. Se usa para armar el enlace del correo de
# recuperación de contraseña.
SITIO_URL = env("SITIO_URL", default="http://localhost:8000").rstrip("/")

# Días que dura el enlace con el que un instituto responde una consulta.
# Se renueva cada vez que la persona escribe un mensaje nuevo.
LEAD_TOKEN_VIGENCIA_DIAS = env.int("LEAD_TOKEN_VIGENCIA_DIAS", default=90)

# Validez del enlace de recuperación de contraseña (segundos): 1 hora.
PASSWORD_RESET_TIMEOUT = env.int("PASSWORD_RESET_TIMEOUT", default=3600)

SPECTACULAR_SETTINGS = {
    "TITLE": "ESTUGUIA API",
    "DESCRIPTION": "API REST de ESTUGUIA consumida por la app Android.",
    "VERSION": "1.0.0",
}

# ---------------------------------------------------------------------
# Internacionalización: español rioplatense (RNF13)
# ---------------------------------------------------------------------
LANGUAGE_CODE = "es-ar"
TIME_ZONE = "America/Argentina/Buenos_Aires"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------
# Archivos estáticos (Tailwind compila a static/dist/)
# ---------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# ---------------------------------------------------------------------
# Correo (envío de leads a institutos con convenio)
# ---------------------------------------------------------------------
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default="django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
EMAIL_USE_SSL = env.bool("EMAIL_USE_SSL", default=False)
# Sin tope, un SMTP que no responde deja colgado el pedido hasta que el
# servidor lo corta (502/500 en Render).
EMAIL_TIMEOUT = env.int("EMAIL_TIMEOUT", default=10)
DEFAULT_FROM_EMAIL = env(
    "DEFAULT_FROM_EMAIL", default="ESTUGUIA <no-responder@estuguia.ar>"
)


def simular_envio(valor):
    """Solo un «no» explícito habilita el envío real.

    ``env.bool`` toma como False un valor vacío o mal escrito, y saldrían
    correos a los institutos sin querer.
    """
    return valor.strip().lower() not in ("false", "0", "no", "off")


# Modo desarrollo: los correos a los institutos se simulan (no sale
# ninguno) y la solicitud sigue su curso como si se hubieran enviado. Los
# correos a las personas usuarias y al equipo no cambian.
LEADS_ENVIO_SIMULADO = simular_envio(
    env.str("LEADS_ENVIO_SIMULADO", default="True")
)

# ---------------------------------------------------------------------
# IA (Gemini detrás de la capa de abstracción de apps/vocacional/ia/)
# ---------------------------------------------------------------------
IA_PROVEEDOR = env("IA_PROVEEDOR", default="gemini")
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
IA_LIMITE_TESTS_DIARIOS = env.int("IA_LIMITE_TESTS_DIARIOS", default=3)
# Total diario de devoluciones con IA de todo el sitio (cuida la cuota).
IA_LIMITE_GLOBAL_DIARIO = env.int("IA_LIMITE_GLOBAL_DIARIO", default=300)
# Modelos en orden de preferencia: si uno falla o tarda, se prueba el
# siguiente; si fallan todos, se usa la devolución de respaldo (sin IA).
# Medido el 16/11/2026 con la clave del proyecto: gemini-3.1-flash-lite fue
# el más estable (2-9 s); gemini-flash-latest y gemini-2.5-flash(-lite) dan
# 404 ("no disponible para usuarios nuevos").
GEMINI_MODELOS = env.list(
    "GEMINI_MODELOS",
    default=[
        "gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.8-flash",
    ],
)
# Plazo de cada intento (mínimo 10: lo exige la API) y de toda la
# devolución; si un modelo se traba, se pasa al siguiente.
IA_TIEMPO_MAXIMO_SEGUNDOS = env.int("IA_TIEMPO_MAXIMO_SEGUNDOS", default=12)
IA_TIEMPO_TOTAL_SEGUNDOS = env.int("IA_TIEMPO_TOTAL_SEGUNDOS", default=40)

# Orientación vocacional profesional: WhatsApp (solo dígitos, con código de
# país y sin el "+", formato de wa.me) y mensaje precargado.
ORIENTACION_WHATSAPP = env("ORIENTACION_WHATSAPP", default="5491137664032")
ORIENTACION_MENSAJE = env(
    "ORIENTACION_MENSAJE",
    default=(
        "Hola, vengo de EstuGuía, hice el test vocacional y me gustaría "
        "consultar para sacar un turno de orientación"
    ),
)

# ---------------------------------------------------------------------
# Google Sign-In (OAuth 2.0)
# ---------------------------------------------------------------------
# Client ID web (Google Cloud > Credenciales > ID de cliente de OAuth).
GOOGLE_OAUTH_CLIENT_ID = env("GOOGLE_OAUTH_CLIENT_ID", default="")
# Secret del mismo cliente: el sitio web lo usa para cambiar el código de
# autorización por el ID token (flujo con redirección).
GOOGLE_OAUTH_CLIENT_SECRET = env("GOOGLE_OAUTH_CLIENT_SECRET", default="")
# URL de vuelta fija (opcional). Por defecto se arma con el dominio del
# pedido: <dominio>/accounts/google/login/callback/. Cada una tiene que
# estar en «URI de redireccionamiento autorizados» del cliente.
GOOGLE_OAUTH_REDIRECT_URI = env("GOOGLE_OAUTH_REDIRECT_URI", default="")
# Client IDs aceptados al validar el ID token (web y Android).
GOOGLE_OAUTH_CLIENT_IDS = env.list("GOOGLE_OAUTH_CLIENT_IDS", default=[])
if GOOGLE_OAUTH_CLIENT_ID and (
    GOOGLE_OAUTH_CLIENT_ID not in GOOGLE_OAUTH_CLIENT_IDS
):
    GOOGLE_OAUTH_CLIENT_IDS = [
        GOOGLE_OAUTH_CLIENT_ID, *GOOGLE_OAUTH_CLIENT_IDS
    ]
# Client ID que usa el botón de Google del sitio web. Por defecto,
# GOOGLE_OAUTH_CLIENT_ID o el primero de GOOGLE_OAUTH_CLIENT_IDS. Sin
# client ID el botón no se muestra.
GOOGLE_OAUTH_WEB_CLIENT_ID = env(
    "GOOGLE_OAUTH_WEB_CLIENT_ID",
    default=GOOGLE_OAUTH_CLIENT_IDS[0] if GOOGLE_OAUTH_CLIENT_IDS else "",
)

# ---------------------------------------------------------------------
# Registro con correo real y verificado
# ---------------------------------------------------------------------
# Comprueba que el dominio del correo tenga registros MX (o A).
CORREO_VERIFICAR_DNS = env.bool("CORREO_VERIFICAR_DNS", default=True)
CORREO_DNS_TIMEOUT_SEGUNDOS = env.float(
    "CORREO_DNS_TIMEOUT_SEGUNDOS", default=3.0
)
# Validez del enlace de activación y espera entre reenvíos.
ACTIVACION_VALIDEZ_HORAS = env.int("ACTIVACION_VALIDEZ_HORAS", default=24)
ACTIVACION_REENVIO_SEGUNDOS = env.int(
    "ACTIVACION_REENVIO_SEGUNDOS", default=60
)
ACTIVACION_REENVIOS_POR_HORA = env.int(
    "ACTIVACION_REENVIOS_POR_HORA", default=5
)

# ---------------------------------------------------------------------
# Sitio web (sesión de Django)
# ---------------------------------------------------------------------
LOGIN_URL = "web:ingresar"
LOGIN_REDIRECT_URL = "web:buscar"
CONTACTO_EMAIL = env("CONTACTO_EMAIL", default="soporte@estuguia.com")

# ---------------------------------------------------------------------
# Monitoreo de fuentes (RNF12: uso ético)
# ---------------------------------------------------------------------
MONITOREO_USER_AGENT = env(
    "MONITOREO_USER_AGENT",
    default="ESTUGUIA-bot/1.0 (+https://estuguia.ar/bot)",
)
# Fallos seguidos de una URL antes de marcarla "con error" y avisar.
MONITOREO_UMBRAL_FALLOS = env.int("MONITOREO_UMBRAL_FALLOS", default=3)

# ---------------------------------------------------------------------
# Estadísticas y popularidad (RF13, RF25, Sección 3.3)
# ---------------------------------------------------------------------
# Personas distintas mínimas para mostrar un indicador o un dato agregado.
ESTADISTICAS_UMBRAL_MINIMO = env.int("ESTADISTICAS_UMBRAL_MINIMO", default=10)
# Proxies delante de Django que agregan X-Forwarded-For (Render: 1).
ESTADISTICAS_PROXIES_CONFIABLES = env.int(
    "ESTADISTICAS_PROXIES_CONFIABLES", default=0
)

# ---------------------------------------------------------------------
# Caché en memoria de cada proceso
# ---------------------------------------------------------------------
# "catalogo" guarda datos públicos (ver apps/catalogo/cache.py). Va aparte
# de "default", que cuenta los intentos de ingreso y de activación.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    },
    "catalogo": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "catalogo",
    },
}
# Rankings, totales y portada, y opciones de los formularios. 0 la apaga.
CATALOGO_CACHE_SEGUNDOS = env.int("CATALOGO_CACHE_SEGUNDOS", default=300)
LISTAS_CACHE_SEGUNDOS = env.int("LISTAS_CACHE_SEGUNDOS", default=3600)

# ---------------------------------------------------------------------
# Suscripción institucional con Mercado Pago (Checkout Pro, Sección 2.5)
# ---------------------------------------------------------------------
# Credenciales de la aplicación (Mercado Pago Developers > Tus
# integraciones > Credenciales). Sin access token, el panel muestra los
# planes pero no deja pagar.
MERCADOPAGO_ACCESS_TOKEN = env("MERCADOPAGO_ACCESS_TOKEN", default="")
MERCADOPAGO_PUBLIC_KEY = env("MERCADOPAGO_PUBLIC_KEY", default="")
# Clave secreta de las notificaciones (Webhooks). Si está, se rechazan las
# notificaciones sin firma válida. Igual se consulta cada pago a la API.
MERCADOPAGO_WEBHOOK_SECRET = env("MERCADOPAGO_WEBHOOK_SECRET", default="")
# URL pública del webhook. Si se omite, se arma con SITIO_URL solo cuando
# es https (Mercado Pago no puede notificar a 127.0.0.1).
MERCADOPAGO_NOTIFICATION_URL = env("MERCADOPAGO_NOTIFICATION_URL", default="")
MERCADOPAGO_TIMEOUT_SEGUNDOS = env.int(
    "MERCADOPAGO_TIMEOUT_SEGUNDOS", default=10
)
# Precio mensual en ARS de los planes pagos (Básico: $0).
SUSCRIPCION_PRECIO_PRO_ARS = env.str(
    "SUSCRIPCION_PRECIO_PRO_ARS", default="60000"
)
SUSCRIPCION_PRECIO_DESTACADO_ARS = env.str(
    "SUSCRIPCION_PRECIO_DESTACADO_ARS", default="120000"
)
# Días que habilita cada pago aprobado.
SUSCRIPCION_DIAS = env.int("SUSCRIPCION_DIAS", default=30)
