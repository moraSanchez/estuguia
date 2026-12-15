# Tareas programadas en Windows

Scripts para correr los comandos periódicos de ESTUGUIA con el
Programador de tareas (RF16 / CU14). Requieren `backend\.venv` creado y
`backend\.env` completo.

| Archivo | Qué hace |
|---|---|
| `ejecutar_comando.ps1` | Activa `backend\.venv`, corre `python manage.py <Comando>`, guarda la salida en `backend\logs\<comando>-<fecha>.log` (se borran los de más de 90 días) y sale con el código del comando. |
| `ejecutar_comando.bat` | Lo mismo, para llamarlo desde `cmd`. |
| `registrar_tarea.ps1` | Crea (o reemplaza) la tarea en el Programador de tareas. |

## Prueba manual

Desde la raíz del repo, en PowerShell:

```powershell
# Simulación: no guarda fuentes ni alertas
powershell -ExecutionPolicy Bypass -File scripts\windows\ejecutar_comando.ps1 `
    -Argumentos "--sincronizar --simular --limite 3"
$LASTEXITCODE   # 0 = bien
```

## Registrar las tareas

No hace falta abrir PowerShell como administradora.

```powershell
# Monitoreo de fuentes: lunes 09:00 (si la PC estaba apagada, corre al
# encenderla)
powershell -ExecutionPolicy Bypass -File scripts\windows\registrar_tarea.ps1

# Vencimiento de suscripciones: todos los días 00:10 (opcional)
powershell -ExecutionPolicy Bypass -File scripts\windows\registrar_tarea.ps1 `
    -Nombre "ESTUGUIA - Vencer suscripciones" `
    -Comando vencer_suscripciones -Diaria -Hora 00:10
```

La tarea corre con el usuario actual y solo con la sesión iniciada.

## Revisar y administrar

```powershell
Start-ScheduledTask -TaskName "ESTUGUIA - Monitoreo de fuentes"   # correr ya
Get-ScheduledTask -TaskName "ESTUGUIA - Monitoreo de fuentes" |
    Get-ScheduledTaskInfo      # LastTaskResult 0 = bien
Unregister-ScheduledTask -TaskName "ESTUGUIA - Monitoreo de fuentes" -Confirm:$false
```

Los logs quedan en `backend\logs\` (ignorados por git).

Para producción ver `scripts/render/README.md`.
