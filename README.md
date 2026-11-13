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

## Estilos del sitio web (Tailwind CSS)

La web usa Tailwind CSS v3.4 con el CLI standalone (sin Node). El
binario y el CSS compilado no se versionan.

1. Descargar `tailwindcss-windows-x64.exe` de la
   [release v3.4.17](https://github.com/tailwindlabs/tailwindcss/releases/tag/v3.4.17)
   y guardarlo como `backend/tailwindcss.exe`.
2. Desde `backend/`:

   ```bash
   # desarrollo: recompila al guardar plantillas o JS
   ./tailwindcss.exe -i static/src/estuguia.css -o static/dist/estuguia.css --watch
   # producción
   ./tailwindcss.exe -i static/src/estuguia.css -o static/dist/estuguia.css --minify
   ```

La configuración está en `backend/tailwind.config.js`. El diseño (paleta,
tipografía Plus Jakarta Sans y componentes) sale del maquetado del equipo.

## Ramas

- `main`: versión estable. Solo recibe cambios por pull request.
- `agus`: rama de trabajo de Agustina (backend, datos, IA, monitoreo).
- `mora`: rama de trabajo de Mora (web, autenticación, API, Android).
