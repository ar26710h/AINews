@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0env\stop.ps1" %*
if errorlevel 1 (
  echo.
  echo [FAILED] see env\logs\stop.log
  pause
)
