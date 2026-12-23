@echo off
title Bot SRT - En ligne
color 0A

:: Ajouter le Python Windows Store au PATH
set PATH=%USERPROFILE%\AppData\Local\Microsoft\WindowsApps;%PATH%

:start
cls
echo.
echo  ==========================================
echo       BOT SRT - LAUNCHER
echo       Dashboard : http://localhost:5002
echo  ==========================================
echo.
echo  [%time%] Demarrage du bot...
echo.

cd /d "%~dp0"
python -u main.py

echo.
echo  ==========================================
echo  [%time%] Le bot s'est arrete !
echo  Redemarrage automatique dans 5 secondes...
echo  ==========================================
echo.
timeout /t 5 /nobreak >nul
goto start
