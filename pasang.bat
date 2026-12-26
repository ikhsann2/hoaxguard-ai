@echo off
setlocal
cd /d "%~dp0"
title Pasang HoaxGuard AI

set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1 && set "PY=python"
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

echo [1/4] Menyiapkan Python
if not exist "backend\.venv\Scripts\python.exe" %PY% -m venv "backend\.venv"
if errorlevel 1 goto gagal
"backend\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r "backend\requirements.txt"
if errorlevel 1 goto gagal

echo [2/4] Menyiapkan konfigurasi dan database
"backend\.venv\Scripts\python.exe" "backend\scripts\init_env.py"
if errorlevel 1 goto gagal
pushd backend
".venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (popd & goto gagal)
popd

echo [3/4] Memasang paket website
pushd frontend
call npm ci --no-fund --no-audit
if errorlevel 1 (popd & goto gagal)

echo [4/4] Membangun website
call npm run build
if errorlevel 1 (popd & goto gagal)
popd

echo.
echo Selesai. Jalankan start.bat untuk membuka HoaxGuard.
if not "%~1"=="auto" pause
exit /b 0

:gagal
echo.
echo Pemasangan berhenti. Baca pesan di atas, perbaiki, lalu jalankan lagi.
pause
exit /b 1
