<#
.SYNOPSIS
    Ejecuta un comando de Django de ESTUGUIA con log en archivo.

.DESCRIPTION
    Pensado para el Programador de tareas de Windows (RF16 / CU14).
    Activa backend\.venv, corre "python manage.py <Comando> <Argumentos>"
    desde backend\, guarda la salida completa en
    backend\logs\<Comando>-<fecha>.log y sale con el mismo código de
    estado que el comando (0 = bien, distinto de 0 = error).
    Los logs de más de -DiasLog días se borran.

.EXAMPLE
    .\ejecutar_comando.ps1
    # monitorear_fuentes --sincronizar (valor por defecto)

.EXAMPLE
    .\ejecutar_comando.ps1 -Comando monitorear_fuentes -Argumentos "--simular --limite 3"

.EXAMPLE
    .\ejecutar_comando.ps1 -Comando vencer_suscripciones
    # sin argumentos
#>
[CmdletBinding()]
param(
    [string]$Comando = "monitorear_fuentes",
    # Argumentos del comando en un solo texto, separados por espacios.
    # Si se omite: "--sincronizar" para monitorear_fuentes y ninguno para
    # el resto. (No pasar -Argumentos "": PowerShell 5.1 descarta el
    # texto vacío al llamar a powershell.exe -File.)
    [string]$Argumentos,
    [int]$DiasLog = 90
)

$ErrorActionPreference = "Stop"

if (-not $PSBoundParameters.ContainsKey("Argumentos")) {
    $Argumentos = ""
    if ($Comando -eq "monitorear_fuentes") { $Argumentos = "--sincronizar" }
}

$backend = (Resolve-Path (Join-Path $PSScriptRoot "..\..\backend")).Path
$activar = Join-Path $backend ".venv\Scripts\Activate.ps1"
$carpetaLogs = Join-Path $backend "logs"
$marca = Get-Date -Format "yyyyMMdd-HHmmss"
$log = Join-Path $carpetaLogs "$Comando-$marca.log"
$utf8 = New-Object System.Text.UTF8Encoding($false)

New-Item -ItemType Directory -Force -Path $carpetaLogs | Out-Null

function Write-Log([string]$texto) {
    [System.IO.File]::AppendAllText($log, $texto + "`r`n", $utf8)
    Write-Output $texto
}

$codigo = 1
try {
    if (-not (Test-Path $activar)) {
        throw "No existe el entorno virtual: $activar"
    }
    . $activar
    Set-Location $backend

    # Salida en UTF-8 aunque la consola de la tarea use otra página.
    $env:PYTHONIOENCODING = "utf-8"
    $env:PYTHONUTF8 = "1"
    try { [Console]::OutputEncoding = $utf8 } catch { }

    $lista = @($Argumentos -split "\s+" | Where-Object { $_ })
    $linea = "python manage.py $Comando $($lista -join ' ')".Trim()
    Write-Log "[$(Get-Date -Format s)] Inicio: $linea"

    # stderr de python llega como ErrorRecord: que no corte el script.
    $ErrorActionPreference = "Continue"
    & python manage.py $Comando @lista 2>&1 | ForEach-Object {
        Write-Log "$_"
    }
    $codigo = $LASTEXITCODE
    $ErrorActionPreference = "Stop"

    Write-Log "[$(Get-Date -Format s)] Fin: código de salida $codigo"
}
catch {
    $ErrorActionPreference = "Continue"
    Write-Log "[$(Get-Date -Format s)] ERROR: $($_.Exception.Message)"
    $codigo = 1
}
finally {
    Get-ChildItem -Path $carpetaLogs -Filter "*.log" -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$DiasLog) } |
        Remove-Item -Force -ErrorAction SilentlyContinue
}

exit $codigo
