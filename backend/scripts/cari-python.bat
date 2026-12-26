@echo off
rem Mengisi variabel PY dengan Python 3.11+ pertama yang ditemukan, termasuk Anaconda di luar PATH.
set "PY="
call :coba py -3
call :coba python
for %%D in ("%ProgramData%\anaconda3" "%USERPROFILE%\anaconda3" "%LOCALAPPDATA%\anaconda3" "%ProgramData%\miniconda3" "%USERPROFILE%\miniconda3" "%LOCALAPPDATA%\miniconda3") do call :conda "%%~D"
if not defined PY exit /b 1
exit /b 0

:coba
if defined PY exit /b 0
%* -c "import sys; sys.exit(sys.version_info[:2] in [(3,m) for m in range(11)])" >nul 2>&1 && set "PY=%*"
exit /b 0

:conda
if defined PY exit /b 0
if not exist "%~1\python.exe" exit /b 0
rem Anaconda butuh folder ini di PATH supaya koneksi HTTPS berfungsi
set "PATH=%~1;%~1\Library\bin;%PATH%"
call :coba "%~1\python.exe"
exit /b 0
