# ESTUGUIA

Plataforma web y móvil de orientación vocacional y búsqueda de institutos
terciarios para personas mayores de 18 años en CABA y GBA.

Proyecto final de la carrera **Analista de Sistemas**, Escuela Da Vinci.
Autoras: Agustina Miranda y Mora Sanchez.

## Estructura

| Carpeta | Contenido |
|---|---|
| `backend/` | Proyecto Django: API REST, web con plantillas + Tailwind, panel de administración, monitoreo de fuentes |
| `mobile/` | App Android nativa (Kotlin + Jetpack Compose + Retrofit) |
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

## App Android

El proyecto de Android Studio está en `mobile/`. La configuración local va
en `mobile/local.properties`, que no se versiona.

### Dirección del backend

La app arma todas las llamadas a partir de `estuguia.apiBaseUrl`:

```properties
# mobile/local.properties
estuguia.apiBaseUrl=http://10.0.2.2:8000/api/v1/
```

- Tiene que terminar en `/api/v1/`.
- Ejemplos:
  - En el emulador, `http://10.0.2.2:8000/api/v1/` llega al `runserver`
    de la PC.
  - En un celular en la misma red Wi-Fi, va la IP de la PC, por ejemplo
    `http://192.168.1.83:8000/api/v1/`. Esa IP también tiene que estar
    en `DJANGO_ALLOWED_HOSTS` de `backend/.env`, y el servidor tiene que
    escuchar en todas las interfaces:
    `python manage.py runserver 0.0.0.0:8000`.
  - Para producción, la URL `https://…/api/v1/` del backend publicado.
- La compilación de debug acepta `http://`. La de release exige
  `https://`, así que para compilarla hay que definir la URL publicada.
- También se puede pasar al compilar con
  `-Pestuguia.apiBaseUrl=…`, que tiene prioridad sobre
  `local.properties`.
- Después de cambiarla, hacé *Sync Project with Gradle Files* en Android
  Studio para que se regenere `BuildConfig`.

### Compilación de release

1. En `mobile/local.properties`, poné la URL publicada, con `https://`.
   Con una `http://` la app compila, pero no se conecta.
2. En Android Studio, *Build → Generate Signed App Bundle or APK* y elegí
   la clave de release. La clave y su contraseña no se versionan.
3. Para que funcione «Continuar con Google», registrá también la huella
   SHA-1 de esa clave (ver abajo).

### Continuar con Google

1. En `mobile/local.properties`, cargá el client ID **web** de Google, el
   mismo que `GOOGLE_OAUTH_CLIENT_IDS` en `backend/.env`:

   ```properties
   estuguia.googleClientId=XXXXXXXX.apps.googleusercontent.com
   ```

   Si la propiedad está vacía, el botón «Continuar con Google» no aparece,
   igual que en la web.
2. Sacá la huella SHA-1 de la clave que firma la app. Para la de debug:

   ```powershell
   keytool -list -v -alias androiddebugkey -storepass android -keypass android -keystore "$env:USERPROFILE\.android\debug.keystore"
   ```

   Copiá el valor de la línea `SHA1:`. Para un build de release, usá la
   huella de la clave de release.
3. Registrala en [Google Cloud Console](https://console.cloud.google.com/),
   en el **mismo proyecto** que el client ID web:
   1. Entrá en *APIs y servicios → Credenciales → Crear credenciales → ID
      de cliente de OAuth*.
   2. Elegí el tipo de aplicación **Android**.
   3. Completá el nombre del paquete `ar.com.estuguia` y pegá la huella
      SHA-1.
   4. Guardá. El cambio puede tardar unos minutos en aplicarse.

   Cada huella (de cada PC de desarrollo y de release) necesita su propio
   cliente Android. Si falta, al elegir la cuenta aparece «No se pudo
   ingresar con Google».

El teléfono o el emulador necesitan tener una cuenta de Google cargada.

## Ramas

- `main`: versión estable. Solo recibe cambios por pull request.
- `agus`: rama de trabajo de Agustina (backend, datos, IA, monitoreo).
- `mora`: rama de trabajo de Mora (web, autenticación, API, Android).
