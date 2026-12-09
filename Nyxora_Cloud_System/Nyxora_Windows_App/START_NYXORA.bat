@echo off
setlocal
cd /d "%~dp0"
title Nyxora - Secret Exposure Monitor

rem --- Find a working Python (no venv, no install needed: the core is standard-library only) ---
set "PYEXE="
for %%P in ("py -3" "python" "python3") do (
  if not defined PYEXE (
    %%~P --version >nul 2>&1 && set "PYEXE=%%~P"
  )
)

if not defined PYEXE (
  echo.
  echo   Python was not found on this computer.
  echo.
  echo   1^) Install Python 3.11 or 3.12 from:  https://www.python.org/downloads/windows/
  echo   2^) On the FIRST installer screen, TICK  "Add python.exe to PATH".
  echo   3^) Then double-click this file again.
  echo.
  pause
  exit /b 1
)

rem --- One-time setup: install the on-device OCR engine used by the screenshot guard ---
rem The core app is standard-library only; this only runs the first time, and only if missing.
%PYEXE% -c "import rapidocr_onnxruntime" >nul 2>&1
if errorlevel 1 (
  echo.
  echo   First run: installing the on-device screenshot OCR engine ^(one time^)...
  echo   This needs internet once; after that Nyxora works fully offline.
  echo.
  %PYEXE% -m pip install --quiet --disable-pip-version-check rapidocr-onnxruntime mss Pillow
  if errorlevel 1 (
    echo   ^(Could not install the OCR engine automatically. The app still starts;
    echo    the screenshot guard will show how to install it manually.^)
  )
)

echo.
echo   Starting Nyxora...  the dashboard will open in your browser.
echo   Keep THIS window open while you use it. Press Ctrl+C here to stop.
echo.

rem Run directly in the browser dashboard.
%PYEXE% main.py --browser
if errorlevel 1 (
  echo.
  echo   Nyxora stopped. If an error appears above, make sure port 8765 is free
  echo   and that no other copy of Nyxora is already running.
  pause
)
exit /b
