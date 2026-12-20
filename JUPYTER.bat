@echo off
title AEDT Link - JupyterLab
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Virtual environment not found ^(.venv^).
  echo Run RUN_ME.bat once first to set up PyAEDT.
  if not defined CI pause
  exit /b 1
)
"%PY%" -c "import jupyterlab" >nul 2>nul
if errorlevel 1 (
  echo Installing JupyterLab into .venv ^(one-time setup^)...
  "%PY%" -m pip install jupyterlab
  if errorlevel 1 (
    echo JupyterLab install failed. Check your internet connection and retry.
    if not defined CI pause
    exit /b 1
  )
)
"%PY%" -m jupyterlab scripts
set "RC=%errorlevel%"
if not defined CI pause
exit /b %RC%
