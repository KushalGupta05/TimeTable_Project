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
echo Starting backend...
echo URL: http://127.0.0.1:8000
echo API docs: http://127.0.0.1:8000/docs
echo.

"%PYTHON_EXE%" -m uvicorn nep_timetable_api.app:app --host 127.0.0.1 --port 8000
