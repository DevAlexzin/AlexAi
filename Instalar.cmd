@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -c "import struct, platform; assert struct.calcsize('P') == 8 and platform.machine().lower() == 'amd64'" >nul 2>&1
    if errorlevel 1 (
        echo Instala Python 3.12 de 64 bits para Windows con el lanzador py.
        echo https://www.python.org/downloads/windows/
        pause
        exit /b 1
    )
    py -3.12 -m venv .venv
    if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error
".venv\Scripts\python.exe" -X utf8 install_model.py
if errorlevel 1 goto error
echo Instalacion lista. Abre Iniciar.cmd para usar AlexAi.
pause
exit /b 0

:error
echo No se pudo terminar la instalacion. Revisa el mensaje anterior.
pause
exit /b 1
