@echo off
setlocal
cd /d "%~dp0"
title Pasang HoaxGuard AI

call "%~dp0backend\scripts\cari-python.bat"
if not defined PY (
  echo Python 3.11 atau lebih baru belum ditemukan.
  echo Pasang dari https://www.python.org/downloads/ dan centang "Add Python to PATH".
  goto gagal
)
node -e "process.exit(+(process.versions.node.split('.')[0] < 20))" >nul 2>&1
if errorlevel 1 (
  echo Node.js 20 atau lebih baru belum ditemukan. Pasang versi LTS dari https://nodejs.org/
  goto gagal
)

rem Hentikan HoaxGuard yang masih berjalan supaya berkasnya bisa diganti
for %%P in (3100 8100) do for /f "tokens=5" %%I in ('netstat -ano ^| findstr /r /c:"127.0.0.1:%%P .*LISTENING"') do taskkill /f /t /pid %%I >nul 2>&1

echo [1/5] Menyiapkan Python
if not exist "backend\.venv\Scripts\python.exe" %PY% -m venv "backend\.venv"
if errorlevel 1 goto gagal
"backend\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r "backend\requirements.txt"
if errorlevel 1 goto gagal
rem Mesin deep learning bersifat tambahan. Bila gagal, aplikasi tetap dipasang
"backend\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r "backend\requirements-ai.txt"

echo [2/5] Menyiapkan konfigurasi dan database
"backend\.venv\Scripts\python.exe" "backend\scripts\init_env.py"
if errorlevel 1 goto gagal
pushd backend
".venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (popd & goto gagal)
popd

echo [3/5] Memasang paket website
pushd frontend
rem Lewati bila daftar paketnya belum berubah sejak pemasangan terakhir
fc package-lock.json node_modules\.terpasang-lock >nul 2>&1 && goto paketsiap
call npm ci --no-fund --no-audit
if errorlevel 1 (popd & goto gagal)
copy /y package-lock.json node_modules\.terpasang-lock >nul
:paketsiap

echo [4/5] Membangun website
call npm run build
if errorlevel 1 (popd & goto gagal)
popd

echo [5/5] Memasang model deep learning
"backend\.venv\Scripts\python.exe" "backend\scripts\pasang_model.py"
copy /y VERSI backend\data\versi-terpasang.txt >nul

echo.
echo Selesai. Jalankan start.bat untuk membuka HoaxGuard.
if not "%~1"=="auto" pause
exit /b 0

:gagal
echo.
echo Pemasangan berhenti. Baca pesan di atas, perbaiki, lalu jalankan lagi.
pause
exit /b 1
