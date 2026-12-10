@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
if not exist ".venv\Scripts\python.exe" ( echo Najpierw uruchom start.bat & pause & goto :eof )
".venv\Scripts\python.exe" -m pip install -r backend\requirements-dev.txt || goto :error
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --distpath dist-exe --workpath build scripts\dama.spec || goto :error
echo.
echo Gotowe: dist-exe\DAMA-Wyceny\DAMA-Wyceny.exe
pause
goto :eof
:error
echo Blad budowania EXE.
pause
