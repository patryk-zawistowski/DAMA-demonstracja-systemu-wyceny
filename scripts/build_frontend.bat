@echo off
chcp 65001 >nul
cd /d "%~dp0\..\frontend"
echo Instalacja zaleznosci frontendu (wymaga Node.js 20+)...
call npm install || goto :error
call npm run build || goto :error
echo Gotowe: frontend\dist
pause
goto :eof
:error
echo Blad budowania frontendu.
pause
