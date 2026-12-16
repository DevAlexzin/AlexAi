@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Ejecuta Instalar.cmd primero.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -X utf8 alexai.py
if errorlevel 1 pause
