@echo off
setlocal
cd /d "%~dp0"
title HoaxGuard AI

set "SIAP=1"
if not exist "frontend\.next\BUILD_ID" set "SIAP="
if not exist "backend\.venv\Scripts\uvicorn.exe" set "SIAP="
fc VERSI backend\data\versi-terpasang.txt >nul 2>&1 || set "SIAP="
if not defined SIAP (
  call "%~dp0pasang.bat" auto
  if errorlevel 1 exit /b 1
)
rem Dipanggil lagi agar PATH Anaconda tersedia untuk server
call "%~dp0backend\scripts\cari-python.bat"
pushd backend
".venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (popd & pause & exit /b 1)
popd
rem Lanjutkan pemasangan model bila sebelumnya terputus. Langsung lewat bila sudah siap
if not exist "backend\data\models\siap.json" "backend\.venv\Scripts\python.exe" "backend\scripts\pasang_model.py"

curl -s -f -o nul http://localhost:3100/api/health && goto siap
start "HoaxGuard backend" /min /d "%~dp0backend" cmd /c ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8100 --no-access-log > data\backend.log 2>&1"
start "HoaxGuard website" /min /d "%~dp0frontend" cmd /c "npm run start > ..\backend\data\website.log 2>&1"

echo Menunggu HoaxGuard siap...
for /l %%i in (1,1,60) do (
  curl -s -f -o nul http://localhost:3100/api/health && goto siap
  timeout /t 1 /nobreak >nul
)
echo HoaxGuard belum menjawab. Pesan dari server:
type backend\data\backend.log
type backend\data\website.log
pause
exit /b 1

:siap
start "" http://localhost:3100
echo HoaxGuard berjalan di http://localhost:3100
echo Untuk berhenti, tutup jendela "HoaxGuard backend" dan "HoaxGuard website" di taskbar.
timeout /t 8 >nul
