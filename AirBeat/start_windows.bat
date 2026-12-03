@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Run setup_windows.bat first.
    popd
    pause
    exit /b 1
)
".venv\Scripts\python.exe" app.py
set "airbeat_result=%errorlevel%"
popd
if not "%airbeat_result%"=="0" pause
exit /b %airbeat_result%

