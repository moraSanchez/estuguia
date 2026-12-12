# Ícono de la app (marca)

Isotipo de `logo_ESTUGUIA.webp` (rosa de los vientos bicolor, aro y libro
abierto) adaptado a ícono cuadrado, sin el texto «EstuGuía», que se vuelve
ilegible por debajo de 64 px. Colores tomados del logo: azul `#2961E2` y
azul marino `#121E38`.

Archivos en `backend/static/web/img/marca/`:

| Archivo | Uso |
|---|---|
| `logo_ESTUGUIA.webp` | Logo original (fuente de la marca) |
| `icono.svg`, `icono-192.png`, `icono-512.png` | Ícono de la app / PWA |
| `icono-maskable*.{svg,png}` | Android (zona segura del 80 %) |
| `icono-apple.svg`, `apple-touch-icon.png` (180) | iOS, a sangre y sin transparencia |
| `favicon.svg`, `favicon.ico` (16/32/48) | Pestaña: solo la rosa de los vientos |
| `manifest.json` | Manifiesto web (nombre, colores e íconos) |

Regenerar (desde `backend/static/web/img/marca/`):

    python ../../../../../docs/diseno/marca/generar_svg.py .
    python ../../../../../docs/diseno/marca/render_png.py icono.svg:512=icono-512.png ...

`render_png.py` usa Playwright con el Edge del sistema. `favicon.ico` se arma
con Pillow a partir de los PNG de 16, 32 y 48 px de `favicon.svg`.
