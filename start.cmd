@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0env\start.ps1" %*
if errorlevel 1 (
  echo.
  echo [FAILED] see env\logs\start.log
  pause
)
