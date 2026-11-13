# ESTUGUIA

Plataforma web y móvil de orientación vocacional y búsqueda de institutos
terciarios para personas mayores de 18 años en CABA y GBA.

Proyecto final de la carrera **Analista de Sistemas**, Escuela Da Vinci.
Autoras: Agustina Miranda y Mora Sanchez.

## Estructura

| Carpeta | Contenido |
|---|---|
| `backend/` | Proyecto Django: API REST, web con plantillas + Tailwind, panel de administración, monitoreo de fuentes |
| `android/` | App Android nativa (Kotlin + Jetpack Compose + Retrofit) |
| `docs/` | Propuesta, DER, contrato de la API y decisiones técnicas |

El modelo de datos y sus ajustes están documentados en
[`docs/decisiones/01-extensiones-der.md`](docs/decisiones/01-extensiones-der.md).

## Ramas

- `main`: versión estable. Solo recibe cambios por pull request.
- `agus`: rama de trabajo de Agustina (backend, datos, IA, monitoreo).
- `mora`: rama de trabajo de Mora (web, autenticación, API, Android).
