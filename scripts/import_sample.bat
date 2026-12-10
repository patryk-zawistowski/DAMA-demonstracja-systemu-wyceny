@echo off
chcp 65001 >nul
cd /d "%~dp0\..\backend"
rem Import przykladowego cennika z wiersza polecen
"..\.venv\Scripts\python.exe" -m app.cli import ..\data\samples\2026-MOSKITIERY.pdf
pause
