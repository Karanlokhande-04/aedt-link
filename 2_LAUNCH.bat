@echo off
title AEDT Link - Launcher
setlocal
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Virtual environment ^(.venv^) not found.
  echo Double-click 1_SETUP.bat first to check your PC and install requirements.
  if not defined CI pause
  exit /b 1
)
if "%~1"=="" (
  "%PY%" "%~dp0quickstart.py" --menu
  set "RC=%errorlevel%"
  echo.
  if not defined CI pause
  exit /b %RC%
)
if /I "%~x1"==".py" (
  "%PY%" %*
  set "RC=%errorlevel%"
  echo.
  if not defined CI pause
  exit /b %RC%
)
"%PY%" "%~dp0quickstart.py" %*
set "RC=%errorlevel%"
echo.
if not defined CI pause
exit /b %RC%
