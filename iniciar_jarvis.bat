@echo off
chcp 65001 >nul
title Jarvis Local Assistant
rem Inicia o Jarvis agora, sem janela de terminal (pythonw).
rem Os registros ficam em logs\jarvis.log
set "PYTHONW=%~dp0.venv\Scripts\pythonw.exe"
if not exist "%PYTHONW%" (
    echo O Jarvis ainda nao foi instalado nesta pasta.
    echo Rode primeiro: instalar_jarvis.bat
    echo.
    pause
    exit /b 1
)
start "" "%PYTHONW%" "%~dp0main.py"
echo Jarvis iniciado, senhor. Ele ja esta ouvindo seus comandos.
echo Para encerrar, diga: jarvis, parar escuta
timeout /t 3 >nul
