# Tareas periódicas en Render (Cron Jobs)

En producción el monitoreo de fuentes (RF16 / CU14) corre como un
**Cron Job** de Render, separado del Web Service. Cada ejecución levanta
un contenedor, corre el comando de Django y termina; el código de salida
del comando marca la corrida como *Succeeded* o *Failed* en el panel, y la
salida queda en los *Logs* del servicio.

| Cron Job | Comando | Horario (UTC) | Equivale en Argentina (UTC-3) |
|---|---|---|---|
| `estuguia-monitoreo` | `python manage.py monitorear_fuentes --sincronizar` | `0 12 * * 1` | lunes 09:00 |
| `estuguia-suscripciones` | `python manage.py vencer_suscripciones` | `10 3 * * *` | todos los días 00:10 |
| `estuguia-leads` (opcional) | `python manage.py reenviar_leads` | `0 13 * * *` | todos los días 10:00 |

> Render interpreta `schedule` siempre en **UTC**. Argentina no tiene
> horario de verano, así que la diferencia es fija: 3 horas.

## Opción A: Blueprint (`render.yaml`)

Agregar estos servicios al `render.yaml` de la raíz del repo, junto al Web
Service. Las variables se comparten con un *Environment Group* (por
ejemplo `estuguia-prod`) para no duplicar secretos.

```yaml
services:
  # ... Web Service de Django ...

  - type: cron
    name: estuguia-monitoreo
    runtime: python
    rootDir: backend
    schedule: "0 12 * * 1"          # lunes 09:00 ART
    buildCommand: pip install -r requirements/prod.txt
    startCommand: python manage.py monitorear_fuentes --sincronizar
    envVars:
      - key: DJANGO_SETTINGS_MODULE
        value: config.settings.prod
      - key: PYTHON_VERSION
        value: "3.12.8"
      - fromGroup: estuguia-prod

  - type: cron
    name: estuguia-suscripciones
    runtime: python
    rootDir: backend
    schedule: "10 3 * * *"          # todos los días 00:10 ART
    buildCommand: pip install -r requirements/prod.txt
    startCommand: python manage.py vencer_suscripciones
    envVars:
      - key: DJANGO_SETTINGS_MODULE
        value: config.settings.prod
      - key: PYTHON_VERSION
        value: "3.12.8"
      - fromGroup: estuguia-prod
```

## Opción B: desde el panel

*New → Cron Job*, conectar el repo y completar:

- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements/prod.txt`
- **Command:** `python manage.py monitorear_fuentes --sincronizar`
- **Schedule:** `0 12 * * 1`
- **Environment:** vincular el mismo Environment Group del Web Service.

## Variables necesarias

- `DJANGO_SETTINGS_MODULE=config.settings.prod`: **obligatoria**, porque
  `manage.py` usa `config.settings.dev` por defecto.
- `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` y la base (`DATABASE_URL`, o
  `DB_*` con `DB_SSLMODE` y `DB_TRANSACTION_POOLER` para Supabase): las
  mismas que el Web Service.
- `vencer_suscripciones` y `reenviar_leads` además necesitan las variables
  de correo (`EMAIL_*`) si envían avisos.

## Notas

- El monitoreo **solo crea alertas pendientes** en `/panel/monitoreo/`;
  nunca modifica el catálogo. Las administradoras las revisan a mano.
- `--sincronizar` crea las fuentes que falten a partir del `sitio_web` de
  cada instituto, así los institutos nuevos quedan vigilados solos.
- No usar `--renderizar` en Render salvo que se agregue
  `playwright install --with-deps chromium` al build (aumenta mucho el
  tiempo de build y la memoria).
- Los Cron Jobs de Render son pagos (se cobran por minuto de ejecución,
  con un mínimo mensual). Una corrida semanal del monitoreo dura pocos
  minutos.
- Probar una corrida con *Trigger Run* desde el panel antes de dejarlo
  programado.
- En desarrollo (Windows), la misma tarea se programa con
  `scripts/windows/registrar_tarea.ps1`.
