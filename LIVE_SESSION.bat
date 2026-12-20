@echo off
title AEDT Link - Live Session
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Virtual environment not found ^(.venv^).
  echo Run RUN_ME.bat once first to set up PyAEDT.
  if not defined CI pause
  exit /b 1
)
"%PY%" -i scripts\00_live.py %*
set "RC=%errorlevel%"
echo.
if not defined CI pause
exit /b %RC%
