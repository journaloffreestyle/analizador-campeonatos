@echo off
setlocal
cd /d "%~dp0"
if not exist "index.html" (
  echo Generando el dashboard por primera vez...
  python actualizar.py --temporadas actual
  if errorlevel 1 (
    echo.
    echo Error al generar el dashboard. Revisa el mensaje anterior.
    pause
    exit /b 1
  )
)
start "" "%~dp0index.html"
