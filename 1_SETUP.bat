@echo off
title AEDT Link - Setup
cd /d "%~dp0"
setlocal
set PY=
py -3 --version >nul 2>nul && set PY=py -3
if not defined PY python --version >nul 2>nul && set PY=python
if not defined PY (
  echo ==============================================================
  echo   AEDT Link - Python not installed
  echo ==============================================================
  echo Python 3.12 is required to run AEDT Link.
  echo   Download size: ~25 MB   ^|   Disk space: ~100 MB
  echo   Location:      default per-user Python folder
  echo.
  where winget >nul 2>nul
  if not errorlevel 1 (
    set ANS=
    if defined CI set ANS=y
    if not defined CI set /p ANS="Install Python 3.12 via winget now? [y/N]: "
    if /I "%ANS%"=="y" goto :install_py
    if /I "%ANS%"=="yes" goto :install_py
    echo Cancelled. Nothing was installed.
    if not defined CI pause
    exit /b 0
  ) else (
    echo Opening https://www.python.org/downloads/
    echo Install Python 3.12 and tick "Add python.exe to PATH", then re-run 1_SETUP.bat.
    if not defined CI start https://www.python.org/downloads/
    if not defined CI pause
    exit /b 1
  )
)
%PY% quickstart.py --setup %*
set RC=%errorlevel%
echo.
if not defined CI pause
exit /b %RC%

:install_py
echo Installing Python 3.12 via winget...
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
echo.
echo DONE. Close this window and double-click 1_SETUP.bat again.
if not defined CI pause
exit /b 1
