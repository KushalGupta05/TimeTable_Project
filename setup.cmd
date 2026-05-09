@echo off
setlocal

set "ROOT=%~dp0"
set "PYTHON_EXE=C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"

cd /d "%ROOT%"

if not exist "%PYTHON_EXE%" (
  echo.
  echo ERROR: Bundled Python runtime not found.
  echo Expected:
  echo %PYTHON_EXE%
  echo.
  echo Open README.md for manual setup instructions.
  exit /b 1
)

echo.
echo [1/2] Installing backend Python dependencies...
"%PYTHON_EXE%" -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo.
echo [2/2] Installing frontend npm dependencies...
cd /d "%ROOT%frontend"
call npm.cmd install
if errorlevel 1 goto :fail

echo.
echo Setup complete.
echo.
echo Next:
echo   1. Run start_dev.cmd
echo   2. Open http://127.0.0.1:5173
echo.
exit /b 0

:fail
echo.
echo Setup failed. Fix the error above and run setup.cmd again.
exit /b 1
