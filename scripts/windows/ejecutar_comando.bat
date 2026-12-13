@echo off
rem Atajo para cmd o para el Programador de tareas: llama a
rem ejecutar_comando.ps1 con los mismos parámetros y devuelve su código.
rem   ejecutar_comando.bat
rem   ejecutar_comando.bat -Comando vencer_suscripciones
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0ejecutar_comando.ps1" %*
exit /b %ERRORLEVEL%
