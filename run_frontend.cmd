@echo off
setlocal

set "ROOT=%~dp0"

cd /d "%ROOT%frontend"

if not exist "node_modules" (
  echo.
  echo ERROR: Frontend dependencies are not installed yet.
  echo Run setup.cmd first.
  exit /b 1
)

echo.
echo Starting frontend dev server...
echo URL: http://127.0.0.1:5173
echo.

call npm.cmd run dev
