@echo off
setlocal
pushd "%~dp0.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Python environment not found. Follow the setup steps in README.md.
    pause
    popd
    exit /b 1
)
".venv\Scripts\python.exe" -u "demo\app.py" %*
set "demo_exit=%errorlevel%"
popd
if not "%demo_exit%"=="0" if "%~1"=="" pause
exit /b %demo_exit%
