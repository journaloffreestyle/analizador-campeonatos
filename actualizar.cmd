@echo off
setlocal
cd /d "%~dp0"
python actualizar.py --temporadas actual
if errorlevel 1 (
  echo.
  echo Error al actualizar. Revisa el mensaje anterior.
  pause
  exit /b 1
)
start "" "%~dp0index.html"
