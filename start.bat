@echo off
title Zidan Assistant
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY="
py -3 -c "import sys;sys.exit(sys.version_info<(3,11))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys;sys.exit(sys.version_info<(3,11))" >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Python 3.11 or newer was not found.
  echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
fc /b requirements.txt .venv\installed.txt >nul 2>&1 || (
  echo Installing the app components, please wait...
  %PY% -m venv .venv || goto fail
  .venv\Scripts\python -m pip install -q -r requirements.txt || goto fail
  copy /y requirements.txt .venv\installed.txt >nul
)
echo The app is running. Keep this window open; closing it stops the app.
.venv\Scripts\python -m backend.run || goto fail
exit /b 0
:fail
echo.
echo Something went wrong. Take a photo of this window.
pause
exit /b 1
