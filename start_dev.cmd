@echo off
setlocal

set "ROOT=%~dp0"

if not exist "%ROOT%frontend\node_modules" (
  echo.
  echo ERROR: Dependencies look incomplete.
  echo Run setup.cmd first.
  exit /b 1
)

echo.
echo Opening backend and frontend in separate terminal windows...
start "NEP Backend" cmd /k "\"%ROOT%run_backend.cmd\""
start "NEP Frontend" cmd /k "\"%ROOT%run_frontend.cmd\""

echo.
echo Wait for both windows to finish starting.
echo Then open: http://127.0.0.1:5173
echo.
exit /b 0
