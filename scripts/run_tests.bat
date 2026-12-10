@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
if not exist ".venv\Scripts\python.exe" ( echo Najpierw uruchom start.bat & pause & goto :eof )
".venv\Scripts\python.exe" -m pip install -r backend\requirements-dev.txt
cd backend
"..\.venv\Scripts\python.exe" -m pytest -v
pause
