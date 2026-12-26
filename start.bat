@echo off
setlocal
cd /d "%~dp0"
title HoaxGuard AI

if not exist "frontend\.next\BUILD_ID" (
  call "%~dp0pasang.bat" auto
  if errorlevel 1 exit /b 1
)
pushd backend
".venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (popd & pause & exit /b 1)
popd

start "HoaxGuard backend" /min /d "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8100"
start "HoaxGuard website" /min /d "%~dp0frontend" cmd /k "npm run start"

echo Menunggu HoaxGuard siap...
for /l %%i in (1,1,60) do (
  curl -s -f -o nul http://localhost:3100/api/health && goto siap
  timeout /t 1 /nobreak >nul
)
echo HoaxGuard belum menjawab. Buka jendela "HoaxGuard backend" dan "HoaxGuard website" di taskbar untuk melihat pesannya.
pause
exit /b 1

:siap
start "" http://localhost:3100
echo HoaxGuard berjalan di http://localhost:3100
echo Untuk berhenti, tutup jendela "HoaxGuard backend" dan "HoaxGuard website" di taskbar.
timeout /t 8 >nul
