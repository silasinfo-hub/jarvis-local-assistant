@echo off
chcp 65001 >nul
title Desinstalar a inicializacao do Jarvis
rem Remove apenas o atalho da pasta Inicializar.
rem O projeto, as configuracoes e a memoria do Jarvis sao mantidos.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\uninstall_windows.ps1" %*
echo.
pause
