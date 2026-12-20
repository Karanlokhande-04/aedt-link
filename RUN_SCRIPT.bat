@echo off
title AEDT Link - Run Script
setlocal
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Virtual environment not found ^(.venv^).
  echo Run RUN_ME.bat once first to set up PyAEDT.
  if not defined CI pause
  exit /b 1
)
if "%~1"=="" (
  echo Drag and drop a .py file onto RUN_SCRIPT.bat, or run:
  echo   RUN_SCRIPT.bat scripts\my_script.py
  if not defined CI pause
  exit /b 1
)
"%PY%" %*
set "RC=%errorlevel%"
echo.
if not defined CI pause
exit /b %RC%
