@echo off
setlocal enabledelayedexpansion
title REDESA - Lima Jardin - Render de areas comunes
cd /d "%~dp0"

set "BL="
for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender*") do (
  if exist "%%D\blender.exe" set "BL=%%D\blender.exe"
)
if not defined BL (
  for /f "delims=" %%P in ('where blender 2^>nul') do set "BL=%%P"
)
if not defined BL (
  echo No se encontro Blender. Instala Blender 5.2 LTS desde blender.org y vuelve a intentar.
  pause
  exit /b 1
)

set "VISTAS=%~1"
if "%VISTAS%"=="" set "VISTAS=all"
set "ANCHO=%~2"
if "%ANCHO%"=="" set "ANCHO=2560"
set "ALTO=%~3"
if "%ALTO%"=="" set "ALTO=1440"
set "MUESTRAS=%~4"
if "%MUESTRAS%"=="" set "MUESTRAS=384"

echo Usando: %BL%
echo Vistas: %VISTAS%   Resolucion: %ANCHO%x%ALTO%   Muestras: %MUESTRAS%
echo Los renders quedan en la carpeta "renders". No cierres esta ventana.
"%BL%" -b --factory-startup -P comunes.py -- %VISTAS% %ANCHO% %ALTO% %MUESTRAS% %5 > render_log.txt 2>&1
echo.
echo TERMINADO. Revisa la carpeta "renders".
type render_log.txt | findstr /l /c:"[REDESA"
endlocal

pause
