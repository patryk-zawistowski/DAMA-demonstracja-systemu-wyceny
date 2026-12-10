@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title DAMA - System wycen moskitier

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto :nopython

if exist ".venv\Scripts\python.exe" goto :run
echo [1/2] Tworzenie srodowiska Python w folderze .venv ...
%PY% -m venv .venv
if errorlevel 1 goto :error
echo [2/2] Instalacja zaleznosci - to potrwa 1-2 minuty ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 goto :error

:run
if not exist "frontend\dist\index.html" goto :nofrontend
cd backend
"..\.venv\Scripts\python.exe" -m app.main
echo.
echo Serwer zostal zatrzymany.
pause
goto :eof

:nopython
echo Nie znaleziono Pythona. Zainstaluj go z python.org i zaznacz "Add python.exe to PATH".
pause
goto :eof

:nofrontend
echo Brak folderu frontend\dist - rozpakuj ponownie cale archiwum ZIP.
pause
goto :eof

:error
echo.
echo Wystapil blad - szczegoly powyzej. Zrob zdjecie tego okna i wyslij.
if exist ".venv" rmdir /s /q ".venv"
pause
