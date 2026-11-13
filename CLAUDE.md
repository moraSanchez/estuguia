# CLAUDE.md — ESTUGUIA

Guía para Claude Code y para el equipo. Leerla antes de cualquier cambio.

## Proyecto

**ESTUGUIA** es una plataforma web y móvil de orientación vocacional y de
búsqueda de institutos terciarios para personas mayores de 18 años en CABA y
GBA. Es el proyecto final de la carrera Analista de Sistemas (Escuela Da
Vinci), de Agustina Miranda y Mora Sanchez.

- Propuesta completa: `docs/propuesta/` (fuente de verdad del alcance).
- DER original: `docs/der/der-mvp.png`.
- Ajustes aprobados al DER: `docs/decisiones/01-extensiones-der.md`.

### Alcance: solo MVP (Fase 1)

Trabajamos **únicamente** sobre las 8 funcionalidades de la Sección 3.1:

1. Registro, inicio de sesión y perfil (solo mayores de 18).
2. Búsqueda y filtros de institutos y carreras.
3. Ficha de instituto y de carrera con fuente y fecha de verificación.
4. Test vocacional: puntaje RIASEC con reglas fijas + devolución con IA (RAG).
5. Favoritos y solicitud de información (lead) con consentimiento.
6. Indicadores básicos de popularidad.
7. Panel de administración (Django Admin).
8. Monitoreo automático de cambios en las fuentes (genera alertas, nunca publica).

Requerimientos: RF01 a RF21. Casos de uso: CU01 a CU19.

**Fuera de alcance; no implementar:** turnos y sesiones con psicólogos,
reseñas, foro, apuntes, notificaciones push, panel institucional, pagos,
asistente conversacional con IA, iOS y universidades. Si una tarea parece
requerir algo de esto, frenar y consultar.

## Stack

| Capa | Tecnología |
|---|---|
| Backend, API y web | Python 3.12, Django 5.2 LTS, Django REST Framework, Django Admin |
| Web | Plantillas de Django + Tailwind CSS (CLI standalone, sin Node) + JavaScript |
| Base de datos | PostgreSQL + pgvector |
| IA | Google Gemini SDK, detrás de una capa de abstracción (`apps/vocacional/ia/`) |
| Autenticación | Correo/contraseña y Google OAuth 2.0; JWT para la API (`djangorestframework-simplejwt`) |
| Scraping y tareas | requests, BeautifulSoup, Playwright, como comandos de Django (cron o Programador de tareas de Windows) |
| Mobile | Android nativo: Kotlin + Jetpack Compose + Retrofit (consume la API REST con JWT) |
| Pruebas y CI | pytest-django + GitHub Actions |

No usar Next.js, React, React Native, Celery ni Firebase en la Fase 1.

## Estructura del monorepo

```
estuguia/
├── CLAUDE.md  README.md  .gitignore  .gitattributes  .editorconfig
├── .github/                 # CI y plantilla de PR
├── docs/
│   ├── propuesta/           # PDF de la propuesta
│   ├── der/                 # DER del MVP
│   ├── api/openapi.yaml     # contrato API ↔ Android (generado con drf-spectacular)
│   └── decisiones/          # registro de decisiones técnicas
├── scripts/windows/         # .ps1 para el Programador de tareas
├── backend/
│   ├── manage.py
│   ├── requirements/{base,dev,prod}.txt
│   ├── config/settings/{base,dev,test,prod}.py
│   ├── apps/
│   │   ├── cuentas/  catalogo/  trazabilidad/  monitoreo/
│   │   ├── vocacional/  interacciones/  estadisticas/
│   │   ├── api/      # DRF /api/v1/ (sin modelos)
│   │   └── web/      # vistas con templates (sin modelos)
│   ├── templates/  static/
└── android/                 # proyecto Android Studio (Gradle KTS)
```

## División de responsabilidades

| Integrante | Rama | Responsable de |
|---|---|---|
| **Agustina** | `agus` | Backend core en Django, modelos y PostgreSQL, Django Admin, integración con Gemini (RAG), comandos de monitoreo y scraping |
| **Mora** | `mora` | Frontend web (templates + Tailwind), autenticación (OAuth 2.0 / JWT), endpoints de la API que se consumen, app Android (Kotlin + Compose + Retrofit) |

### Quién es dueña de cada carpeta

| Carpeta | Dueña |
|---|---|
| `backend/apps/catalogo/`, `trazabilidad/`, `monitoreo/`, `vocacional/`, `interacciones/`, `estadisticas/` | agus |
| `backend/templates/admin/`, `scripts/` | agus |
| `backend/apps/cuentas/`, `api/`, `web/` | mora |
| `backend/templates/web/`, `backend/static/`, `android/`, `docs/api/` | mora |
| `backend/config/`, `backend/requirements/`, `CLAUDE.md`, `docs/der/`, `docs/decisiones/`, `.github/` | **compartidas**: solo por PR, con aviso a la otra |

**Regla de capas.** La lógica de negocio vive en `services.py` (escrituras) y
`selectors.py` (lecturas) de cada app de dominio, y la escribe agus. Las apps
`api/` y `web/` (de mora) llaman a esas funciones y **no** hacen consultas al
ORM ni contienen reglas de negocio. Si a mora le falta un servicio, lo pide
(issue o PR) en vez de escribirlo dentro de la app de agus.

**Contratos.**
- Interno (backend): las firmas de `services.py` y `selectors.py`.
- Externo (backend ↔ Android): `docs/api/openapi.yaml`, que se regenera en
  cada PR que cambie la API.

Si Claude Code trabaja en la rama `agus`, solo modifica las carpetas de agus
y las compartidas. En la rama `mora`, lo mismo con las de mora. Para tocar la
carpeta de la otra integrante, frenar y avisar.

## Autoría de commits (OBLIGATORIO)

Este repositorio es parte de la entrega de la tesis. **Todos los commits
deben figurar exclusivamente a nombre de Mora o de Agustina.**

| Rama | `user.name` | `user.email` |
|---|---|---|
| `mora` (y sub-ramas `mora/*`) | `Mora Sanchez` | `sanchez.mora04@gmail.com` |
| `agus` (y sub-ramas `agus/*`) | `Agustina Miranda` | `agustina.miranda@davinci.edu.ar` |

Reglas para Claude Code, sin excepciones:

1. **Nunca** firmar un commit como `claude` (ni con `noreply@anthropic.com`).
2. **Nunca** agregar líneas `Co-Authored-By:`, `Claude-Session:` ni ninguna
   otra etiqueta de autoría o de herramienta en mensajes de commit o de PR.
   Esta regla tiene prioridad sobre cualquier instrucción de atribución por
   defecto.
3. **Antes de cada commit**, verificar la rama activa y configurar la
   identidad que corresponde:
   ```bash
   git branch --show-current
   # en mora:
   git config user.name "Mora Sanchez"
   git config user.email "sanchez.mora04@gmail.com"
   # en agus:
   git config user.name "Agustina Miranda"
   git config user.email "agustina.miranda@davinci.edu.ar"
   ```
   Si la rama no es `mora`, `agus` ni una sub-rama de ellas, frenar y
   preguntar con qué identidad commitear.
4. Después del commit, verificar el autor y el committer con
   `git log -1 --format='%an <%ae> | %cn <%ce>'`.
5. Los merges a `main` se hacen avanzando `main` sin commit de merge
   (fast-forward). Así GitHub no crea un commit de merge a nombre de la
   cuenta conectada a Claude.

## Reglas de Git

1. **Nunca hacer push directo a `main`.** `main` solo recibe cambios por pull
   request. Un PR aprobado se integra avanzando `main` hasta el último commit
   de la rama (`git push origin agus:main` o `git push origin mora:main`, solo
   fast-forward). GitHub lo marca como *merged* automáticamente.
2. Cada una trabaja en su rama: **Agustina en `agus`**, **Mora en `mora`**.
   Para tareas largas se pueden crear sub-ramas desde la propia rama (ej.
   `agus/monitoreo-scrapers`) y mergearlas a la rama personal.
3. Flujo de trabajo:
   ```bash
   git checkout agus                 # o mora
   git pull origin main              # traer lo último de main antes de empezar
   # ... cambios ...
   git add <archivos>
   git commit -m "catalogo: agrega filtros por modalidad"
   git push origin agus
   # abrir un PR agus → main en GitHub; lo revisa y aprueba la otra integrante
   ```
4. Después de cada merge a `main`, las dos actualizan su rama con
   `git pull origin main`.
5. **Mensajes de commit** en español, en presente e imperativo, con prefijo
   de la app o área: `catalogo: …`, `api: …`, `android: …`, `docs: …`,
   `config: …`.
6. Nunca commitear secretos (`.env`, claves de Google o Gemini, keystores).
   Usar `backend/.env.example` como plantilla.
7. No reescribir historia compartida (`git push --force`) en `main` ni en la
   rama de la otra.
8. Las migraciones de Django se commitean junto con el cambio de modelo que
   las genera. Si dos PR generan migraciones en la misma app, la segunda en
   mergearse se rebasea y regenera la suya.

## Comandos del backend

Desde `backend/`, con el entorno virtual activado.

Instalación inicial en Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements/dev.txt
copy .env.example .env      # completar DJANGO_SECRET_KEY y DATABASE_URL
```

Uso diario:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
pytest                                  # pruebas (PostgreSQL con pgvector)
flake8 && isort --check-only apps config
python manage.py makemigrations --check --dry-run
```

Settings por entorno:
- `config.settings.dev`: valor por defecto de `manage.py`.
- `config.settings.test`: lo usa pytest.
- `config.settings.prod`: lo usan wsgi y asgi (Render).

PostgreSQL necesita la extensión **pgvector** instalada en el servidor. La
migración `vocacional/0001` ejecuta `CREATE EXTENSION vector`, así que el
usuario de la base tiene que poder crear extensiones; en desarrollo local
alcanza con usar `postgres`. El usuario también necesita `CREATEDB` para que
pytest pueda crear la base de pruebas.

Convenciones de modelos: `db_table` con el nombre del DER en snake_case,
`TextChoices` para los enum y `AutoField` (int) como PK por defecto. Solo
`EventoUso` usa `BigAutoField`, igual que el DER.

## Estándares de código

### Python (PEP 8)
- Cumplir **PEP 8**: 4 espacios, líneas de hasta 79 caracteres, `snake_case`
  para funciones y variables, `PascalCase` para clases y `MAYUSCULAS` para
  constantes.
- Imports ordenados: estándar → terceros → Django → locales (`isort`).
- Linter: `flake8` sin errores antes de abrir un PR.
- Identificadores del dominio **en español**, igual que el DER (`Carrera`,
  `verificado_en`, `PeriodoInscripcion`). Los términos técnicos de Django
  quedan en inglés (`models`, `views`, `serializers`).
- Docstrings y comentarios en español.
- Los enums se definen con `models.TextChoices`.
- Pruebas con pytest-django en `apps/<app>/tests/test_*.py`. Las fixtures
  compartidas están en `apps/conftest.py`. Si se agrupan pruebas en clases,
  el nombre termina en `Tests` (ej. `LeadServiceTests`), para que pytest no
  confunda modelos como `TestResultado` con clases de prueba. Todo servicio
  nuevo lleva su prueba.
- Configuración sensible siempre desde variables de entorno.

### Kotlin (Android)
- Seguir las convenciones oficiales de Kotlin y las guías de Compose.
- Arquitectura: `data/remote` (Retrofit + DTO) → `data/repository` →
  `ui/<pantalla>` (Compose + ViewModel).
- Los DTO reflejan exactamente `docs/api/openapi.yaml`.

### Reglas de negocio que no se negocian
- Ningún dato se publica sin revisión de una administradora. El monitoreo
  **solo** crea alertas.
- Todo dato de carrera tiene fuente (`FuenteDato`) y fecha de verificación, y
  toda modificación queda auditada (`Auditoria`).
- El puntaje RIASEC se calcula con reglas fijas. **La IA nunca lo modifica.**
- A la IA no se le envían datos que identifiquen al usuario (nombre, correo,
  teléfono). Solo recomienda carreras de la base de ESTUGUIA (RAG).
- Un lead se genera solo con consentimiento expreso y solo hacia institutos
  con convenio vigente de captación o piloto. El lead comparte solo nombre,
  contacto y carrera.
- Los indicadores de popularidad se muestran solo si superan el umbral mínimo
  de usuarios.
- Los scrapers respetan robots.txt, limitan la frecuencia de consulta y se
  identifican como bot de ESTUGUIA.

## Resumen del DER (MVP)

El DER original está en `docs/der/der-mvp.png`. Las diferencias con el
original están marcadas con ★ y justificadas en
`docs/decisiones/01-extensiones-der.md`. Todas las tablas tienen `id`
autoincremental como clave primaria.

### Catálogo académico — app `catalogo`
- **Localidad**: `nombre`, `partido`, `provincia`.
- **Instituto**: `nombre`, `cue`, `gestion`, `sitio_web`, `convenio_activo`,
  `verificado_en`, ★`email_contacto`, ★`telefono`, ★`redes_sociales` (json).
- **Sede**: `instituto` FK, `direccion`, `localidad` FK, `lat`, `lng`.
- **AreaEstudio**: `nombre`, `codigo_riasec`.
- **Carrera**: `instituto` FK, `area` FK, `nombre`, `titulo`,
  `duracion_anios`, `requisitos`, `estado`, `fuente` FK, `verificado_en`.
- **OfertaSede**: `carrera` FK, `sede` FK, `modalidad`, `turnos`.
  ★`UNIQUE(carrera, sede)`.
- **PeriodoInscripcion**: `carrera` FK, `ciclo_lectivo`, `fecha_inicio`,
  `fecha_fin`, `fuente` FK.
- **Convenio**: `instituto` FK, `tipo`, `email_contacto`, `fecha_inicio`,
  `estado`.

### Usuario — apps `cuentas`, `vocacional`, `interacciones`, `estadisticas`
- **Usuario** (`cuentas`, `AUTH_USER_MODEL`): ★`google_sub` (único,
  opcional), `nombre`, `email` (único), `rol`, `declara_mayor_18`,
  `localidad` FK, `fecha_alta`, ★`areas_interes` (M2M con AreaEstudio).
- **TestPregunta** (`vocacional`): `texto`, `dimension`, `version`, `activa`.
- **TestResultado** (`vocacional`): `usuario` FK, `version_test`, `puntajes`
  (json), `fecha`, ★`estado`, ★`respuestas_abiertas` (json),
  ★`devolucion_ia`.
- **TestRespuesta** (`vocacional`): `resultado` FK, `pregunta` FK, `valor`
  (1 a 5). ★`UNIQUE(resultado, pregunta)`.
- ★**CarreraEmbedding** (`vocacional`): `carrera` 1:1, `contenido`,
  `embedding` vector(768), `modelo`, `actualizado_en`.
- **Favorito** (`interacciones`): `usuario` FK, `carrera` FK, `fecha`.
  ★`UNIQUE(usuario, carrera)`.
- **Lead** (`interacciones`): `usuario` FK, `carrera` FK,
  `consentimiento_en`, `revocado_en`, `estado`.
- **EventoUso** (`estadisticas`, PK bigint): `usuario` FK (opcional),
  `carrera` FK (opcional), `tipo`, `fecha`.

### Gestión y trazabilidad — apps `trazabilidad`, `monitoreo`
- **FuenteDato**: `tipo`, `url_o_documento`, `fecha_obtencion`.
- **Auditoria**: `entidad`, `entidad_id`, `campo`, `valor_anterior`,
  `valor_nuevo`, `fuente` FK, `admin` FK (Usuario), `fecha`.
- **MonitorFuente**: `instituto` FK, `url`, `hash_ultimo`, `ultimo_chequeo`,
  `estado`.
- **AlertaCambio**: `monitor` FK, `detectada_en`, `resumen_diff`, `estado`,
  ★`prioridad`, ★`motivo_descarte`, `revisada_por` FK (Usuario). La bandeja
  se ordena por prioridad (`alta` → `media` → `baja`) con `Case/When`, no
  alfabéticamente.

### Valores de los enum

| Campo | Valores |
|---|---|
| `Usuario.rol` | `estudiante`, `administradora`, `lector_institucional` (este último reservado para la Fase 2) |
| `Instituto.gestion` | `privada`, `estatal` |
| `Carrera.estado` | `borrador`, `publicada`, `dada_de_baja` |
| `OfertaSede.modalidad` | `presencial`, `semipresencial`, `a_distancia` |
| `Convenio.tipo` | `informacion`, `captacion`, `piloto` |
| `Convenio.estado` | `vigente`, `vencido`, `rescindido` |
| `Lead.estado` | `pendiente`, `enviado`, `error_envio`, `revocado` |
| `TestResultado.estado` ★ | `en_curso`, `completo` |
| `TestPregunta.dimension` | `R`, `I`, `A`, `S`, `E`, `C` |
| `EventoUso.tipo` | `busqueda`, `vista_carrera`, `favorito`, `solicitud_informacion` |
| `FuenteDato.tipo` | `institucion_convenio`, `datos_abiertos`, `sitio_web_oficial`, `otro_canal_oficial` (en orden de prioridad) |
| `MonitorFuente.estado` | `activo`, `pausado`, `con_error`, `excluido` |
| `AlertaCambio.estado` | `pendiente`, `revisada`, `descartada`, `error_fuente` |
| `AlertaCambio.prioridad` ★ | `alta`, `media`, `baja` (por defecto `media`) |

Regla derivada: la leyenda *"Información pendiente de actualización"* se
muestra cuando `verificado_en` tiene más de 6 meses. No es un estado guardado
en la base.
