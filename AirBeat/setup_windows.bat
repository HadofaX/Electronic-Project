@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "airbeat_pause=1"
if /i "%~1"=="--no-pause" set "airbeat_pause=0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>&1
    if not errorlevel 1 goto :install
)

py -3 -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 (
    py -3 -m venv .venv || goto :fail
    goto :install
)
python -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 goto :python_missing
python -m venv .venv || goto :fail

:install
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto :fail
".venv\Scripts\python.exe" -c "import tkinter, serial, sounddevice; from audio import load_bank; print('Verified', len(load_bank()), 'playable instrument zones.')" || goto :fail
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0create_windows_shortcut.ps1"
if errorlevel 1 echo Desktop shortcut creation failed. You can still run start_windows.bat.
echo Setup complete. Open AirBeat from the desktop or run start_windows.bat.
set "airbeat_result=0"
goto :done

:python_missing
echo Python 3.11 or newer is required. Install 64-bit Python with Tcl/Tk enabled.
goto :fail

:fail
echo AirBeat setup failed. Check the error above and rerun setup_windows.bat.
set "airbeat_result=1"

:done
popd
if "%airbeat_pause%"=="1" pause
exit /b %airbeat_result%

