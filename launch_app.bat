@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
set "RUNPY="
for %%P in (
  "%LocalAppData%\Python\pythoncore-3.14-64\python.exe"
  "%LocalAppData%\Python\bin\python.exe"
  "%LocalAppData%\Programs\Python\Python314\python.exe"
  "%ProgramFiles%\Python314\python.exe"
  "C:\Python314\python.exe"
  "%LocalAppData%\Programs\Python\Python313\python.exe"
  "%LocalAppData%\Programs\Python\Python312\python.exe"
  "%LocalAppData%\Programs\Python\Python311\python.exe"
  "%SystemRoot%\py.exe"
) do if not defined RUNPY call :check "%%~P"
for %%N in (python.exe py.exe) do for /f "delims=" %%P in ('where %%N 2^>nul ^| findstr /i /v /l /c:"WindowsApps"') do if not defined RUNPY call :check "%%P"
if not defined RUNPY (
  echo Python 3.10+ with tkinter was not found. Check your Python installation.
  pause
  exit /b 1
)
if /i "%~1"=="--check" (
  "%RUNPY%" -B -X utf8 -c "import app, sys, tkinter, shutil; print(sys.executable, sys.version); print('Tk', tkinter.TkVersion); print(shutil.which('ffmpeg'), shutil.which('ffprobe')); sys.exit(int(not all(map(shutil.which, ['ffmpeg','ffprobe']))))"
  exit /b
)
for %%P in ("%RUNPY%") do if /i "%%~nxP"=="python.exe" if exist "%%~dpPpythonw.exe" (
  start "" "%%~dpPpythonw.exe" -B -X utf8 "%~dp0app.py"
  exit /b
)
"%RUNPY%" -B -X utf8 "%~dp0app.py"
if errorlevel 1 pause
exit /b

:check
if not exist "%~1" exit /b
"%~1" -B -c "import sys, tkinter; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 set "RUNPY=%~1"
exit /b
