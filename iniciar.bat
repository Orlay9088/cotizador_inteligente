@echo off
rem ============================================================
rem  Sistema de Cotizacion Inteligente - Iniciador (Windows)
rem ============================================================
cd /d "%~dp0"

echo [1/3] Instalando dependencias (si hace falta)...
python -m pip install -r requirements.txt --quiet

echo [2/3] Iniciando servidor en http://127.0.0.1:8080
cd backend
start "" http://127.0.0.1:8080
python run.py

echo.
echo El servidor termino. Presione cualquier tecla para cerrar.
pause >nul
