<#
.SYNOPSIS
    Registra en el Programador de tareas la ejecución periódica de un
    comando de ESTUGUIA (por defecto, el monitoreo semanal de fuentes).

.DESCRIPTION
    La tarea corre ejecutar_comando.ps1 con el usuario actual (sin pedir
    contraseña, por eso solo corre con la sesión iniciada). Si la PC
    estaba apagada a la hora programada, corre apenas se enciende
    (StartWhenAvailable). No hace falta abrir PowerShell como
    administradora.

.EXAMPLE
    .\registrar_tarea.ps1
    # "ESTUGUIA - Monitoreo de fuentes", lunes 09:00

.EXAMPLE
    .\registrar_tarea.ps1 -Nombre "ESTUGUIA - Vencer suscripciones" `
        -Comando vencer_suscripciones -Diaria -Hora 00:10
#>
[CmdletBinding()]
param(
    [string]$Nombre = "ESTUGUIA - Monitoreo de fuentes",
    [string]$Comando = "monitorear_fuentes",
    # Si se omite: "--sincronizar" para monitorear_fuentes y ninguno para
    # el resto.
    [string]$Argumentos,
    [System.DayOfWeek]$Dia = "Monday",
    [string]$Hora = "09:00",
    [switch]$Diaria,
    [int]$HorasMaximas = 2
)

$ErrorActionPreference = "Stop"

$script = (Resolve-Path (Join-Path $PSScriptRoot "ejecutar_comando.ps1")).Path
$backend = (Resolve-Path (Join-Path $PSScriptRoot "..\..\backend")).Path

if (-not $PSBoundParameters.ContainsKey("Argumentos")) {
    $Argumentos = ""
    if ($Comando -eq "monitorear_fuentes") { $Argumentos = "--sincronizar" }
}

# Siempre se pasa -Argumentos: el Programador de tareas conserva las
# comillas vacías, así ejecutar_comando.ps1 no aplica su valor por defecto.
$argsComando = "-Comando $Comando -Argumentos `"$Argumentos`""

$accion = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument ("-NoProfile -NonInteractive -ExecutionPolicy Bypass " +
               "-WindowStyle Hidden -File `"$script`" $argsComando") `
    -WorkingDirectory $backend

$momento = [datetime]::ParseExact($Hora, "HH:mm", $null)
if ($Diaria) {
    $disparador = New-ScheduledTaskTrigger -Daily -At $momento
} else {
    $disparador = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $Dia `
        -At $momento
}

$opciones = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -RunOnlyIfNetworkAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours $HorasMaximas)

$usuario = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $Nombre -Action $accion `
    -Trigger $disparador -Settings $opciones -Principal $usuario `
    -Description "ESTUGUIA: python manage.py $Comando (log en backend\logs)" `
    -Force | Out-Null

Get-ScheduledTask -TaskName $Nombre | Get-ScheduledTaskInfo |
    Select-Object TaskName, NextRunTime, LastRunTime, LastTaskResult
