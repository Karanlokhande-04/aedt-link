@echo off
title PyAEDT Quickstart
cd /d "%~dp0"
set PY=
py -3 --version >nul 2>nul && set PY=py -3
if not defined PY python --version >nul 2>nul && set PY=python
if not defined PY (
  echo Python is not installed.
  where winget >nul 2>nul
  if not errorlevel 1 (
    echo Installing Python 3.12 automatically - click Yes if Windows asks...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    echo.
    echo DONE. Now CLOSE this window and double-click RUN_ME.bat again.
  ) else (
    start https://www.python.org/downloads/
    echo Install Python 3.12 from the page that just opened.
    echo IMPORTANT: tick "Add python.exe to PATH". Then run RUN_ME.bat again.
  )
  if not defined CI pause
  exit /b 1
)
%PY% quickstart.py %*
set RC=%errorlevel%
echo.
if not defined CI pause
exit /b %RC%
