@echo off
setlocal

set "ROOT=%~dp0"
cd /d "%ROOT%"
set "PYTHON_EXE=python"
if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=%ROOT%.venv\Scripts\python.exe"

echo Starting backend...
echo URL: http://127.0.0.1:8000
echo API docs: http://127.0.0.1:8000/docs
echo.

"%PYTHON_EXE%" -m uvicorn nep_timetable_api.app:app --host 127.0.0.1 --port 8000
