#!/usr/bin/env bash
# Build de Render (Root Directory: backend, Build Command: ./build.sh).
# Las migraciones van aparte, en el Pre-Deploy Command.
set -euo pipefail

cd "$(dirname "$0")"

# manage.py usa config.settings.dev si no se define.
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.prod}"

# La misma versión que se usa en desarrollo (ver README.md).
TAILWIND_VERSION="v3.4.17"
TAILWIND_BIN="./tailwindcss-linux-x64"

pip install -r requirements/prod.txt

curl -fsSL --retry 3 -o "$TAILWIND_BIN" \
  "https://github.com/tailwindlabs/tailwindcss/releases/download/${TAILWIND_VERSION}/tailwindcss-linux-x64"
chmod +x "$TAILWIND_BIN"
"$TAILWIND_BIN" -i static/src/estuguia.css -o static/dist/estuguia.css --minify

python manage.py collectstatic --noinput
