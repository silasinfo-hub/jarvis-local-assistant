@echo off
chcp 65001 >nul
title Instalar o Jarvis
rem Instala o Jarvis e configura a inicializacao automatica no Windows.
rem Nao precisa de administrador. Pode rodar de novo sem problema.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install_windows.ps1" %*
echo.
pause
