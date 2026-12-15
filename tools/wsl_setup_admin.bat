@echo off
REM Run this file as Administrator (right-click -> Run as administrator).
REM It installs the WSL optional components and Ubuntu, logs to wsl-install.log.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0wsl_setup.ps1"
echo.
echo Done. If WSL asks for a reboot, restart the PC and come back.
pause
