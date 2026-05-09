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
echo Building frontend...
echo.

call npm.cmd run build
